import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from chatbot.app import create_app
from chatbot.core.config import Settings
from chatbot.schemas.document import IndexedDocument
from chatbot.services.auth_service import AuthService
from chatbot.services.conversation_service import ConversationService
from chatbot.services.document_paths import DocumentPathResolver
from chatbot.services.usage_service import UsageService
from fakes import FakeChatRepository, FakeUsageRepository, FakeUserRepository, RecordingAnswerer

PASSWORD = "Passw0rd!x"


class FakeIndex:
    def index_file(self, path: Path, source: str, *, replace: bool = False, **_):
        return IndexedDocument(source=source, chunks=3, file_hash="abc")


class FakeContainer:
    def __init__(self, root: Path, *, with_sql: bool = True, allow_registration: bool = True):
        self.chat_repository = FakeChatRepository()
        usage_repo = FakeUsageRepository(self.chat_repository.ledger)
        self.auth_service = AuthService(
            FakeUserRepository(),  # type: ignore[arg-type]
            secret_key="s" * 32,
            algorithm="HS256",
            token_expire_minutes=5,
            allow_registration=allow_registration,
        )
        self.conversation_service = ConversationService(
            self.chat_repository,  # type: ignore[arg-type]
            usage_repo,  # type: ignore[arg-type]
            RecordingAnswerer("hello world"),  # type: ignore[arg-type]
            RecordingAnswerer("sql answer") if with_sql else None,  # type: ignore[arg-type]
        )
        self.usage_service = UsageService(usage_repo)  # type: ignore[arg-type]
        self.index_service = FakeIndex()
        self.path_resolver = DocumentPathResolver(root)

    async def close(self) -> None:
        pass


def _client(root: Path, **kwargs) -> TestClient:
    async def factory(_: Settings) -> FakeContainer:
        return FakeContainer(root, **kwargs)

    return TestClient(create_app(Settings(_env_file=None), factory))


def _register_and_login(client: TestClient, username: str = "ann") -> dict[str, str]:
    body = {"username": username, "email": f"{username}@example.com", "password": PASSWORD}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    response = client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def client(tmp_path: Path):
    (tmp_path / "doc.md").write_text("hello")
    with _client(tmp_path) as test_client:
        yield test_client


@pytest.fixture
def auth(client: TestClient) -> dict[str, str]:
    return _register_and_login(client)  # first user => administrator


def test_health(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "healthy"


# ------------------------------------------------------------------------ auth
def test_register_login_and_profile(client: TestClient, auth) -> None:
    me = client.get("/api/v1/auth/me", headers=auth).json()

    assert me["username"] == "ann"
    assert me["is_admin"] is True
    assert "password" not in json.dumps(me)

    updated = client.patch("/api/v1/auth/me", headers=auth, json={"full_name": "Ann A"})
    assert updated.json()["full_name"] == "Ann A"


def test_login_with_email_and_wrong_password(client: TestClient, auth) -> None:
    ok = client.post(
        "/api/v1/auth/login", json={"username": "ann@example.com", "password": PASSWORD}
    )
    bad = client.post("/api/v1/auth/login", json={"username": "ann", "password": "wrong"})

    assert ok.status_code == 200
    assert bad.status_code == 401


def test_duplicate_username_conflicts(client: TestClient, auth) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "ANN", "email": "other@example.com", "password": PASSWORD},
    )

    assert response.status_code == 409


def test_register_validates_input(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "a", "email": "not-an-email", "password": "short"},
    )

    assert response.status_code == 422


def test_registration_can_be_disabled(tmp_path: Path) -> None:
    with _client(tmp_path, allow_registration=False) as client:
        response = client.post(
            "/api/v1/auth/register",
            json={"username": "ann", "email": "ann@example.com", "password": PASSWORD},
        )

    assert response.status_code == 403


def test_change_password(client: TestClient, auth) -> None:
    wrong = client.post(
        "/api/v1/auth/change-password",
        headers=auth,
        json={"current_password": "nope", "new_password": "NewPassw0rd!"},
    )
    ok = client.post(
        "/api/v1/auth/change-password",
        headers=auth,
        json={"current_password": PASSWORD, "new_password": "NewPassw0rd!"},
    )
    relogin = client.post(
        "/api/v1/auth/login", json={"username": "ann", "password": "NewPassw0rd!"}
    )

    assert (wrong.status_code, ok.status_code, relogin.status_code) == (401, 204, 200)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/v1/auth/me"),
        ("get", "/api/v1/sessions"),
        ("get", "/api/v1/usage/summary"),
        ("post", "/api/v1/chat"),
        ("post", "/api/v1/knowledge/sync-folder"),
    ],
)
def test_endpoints_require_authentication(client: TestClient, method: str, path: str) -> None:
    response = getattr(client, method)(path)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_invalid_token_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"})

    assert response.status_code == 401


# ------------------------------------------------------------------------ chat
def test_chat_creates_session_and_reports_usage(client: TestClient, auth) -> None:
    response = client.post("/api/v1/chat", headers=auth, json={"question": "hi"})

    body = response.json()
    assert response.status_code == 200
    assert body["answer"] == "hello world"
    assert body["usage"]["total_tokens"] == 15
    assert body["sources"] == ["doc.md"]

    follow_up = client.post(
        "/api/v1/chat", headers=auth, json={"question": "more", "session_id": body["session_id"]}
    )
    assert follow_up.json()["session_id"] == body["session_id"]


def test_chat_validates_input(client: TestClient, auth) -> None:
    response = client.post("/api/v1/chat", headers=auth, json={"question": ""})

    assert response.status_code == 422


def test_chat_stream_events(client: TestClient, auth) -> None:
    response = client.post("/api/v1/chat/stream", headers=auth, json={"question": "hi"})

    events = [
        line.removeprefix("data: ")
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    assert events[-1] == "[DONE]"
    parsed = [json.loads(e) for e in events[:-1]]
    assert [e["type"] for e in parsed] == ["session", "token", "token", "done"]
    assert "".join(e["content"] for e in parsed if e["type"] == "token") == "hello world"
    assert parsed[-1]["usage"]["total_tokens"] == 15
    assert parsed[-1]["session_id"] == parsed[0]["session_id"]


def test_sql_mode(client: TestClient, auth) -> None:
    response = client.post("/api/v1/chat", headers=auth, json={"question": "count", "mode": "sql"})

    assert response.json()["answer"] == "sql answer"


def test_sql_mode_disabled_returns_503(tmp_path: Path) -> None:
    with _client(tmp_path, with_sql=False) as client:
        headers = _register_and_login(client)
        response = client.post(
            "/api/v1/chat", headers=headers, json={"question": "count", "mode": "sql"}
        )

    assert response.status_code == 503


# -------------------------------------------------------------------- sessions
def test_session_history_lifecycle(client: TestClient, auth) -> None:
    chat = client.post("/api/v1/chat", headers=auth, json={"question": "first question"}).json()
    session_id = chat["session_id"]

    sessions = client.get("/api/v1/sessions", headers=auth).json()
    assert [s["title"] for s in sessions] == ["first question"]

    messages = client.get(f"/api/v1/sessions/{session_id}/messages", headers=auth).json()
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[1]["total_tokens"] == 15

    renamed = client.patch(
        f"/api/v1/sessions/{session_id}", headers=auth, json={"title": "Renamed"}
    )
    assert renamed.json()["title"] == "Renamed"

    assert client.delete(f"/api/v1/sessions/{session_id}", headers=auth).status_code == 204
    assert client.get(f"/api/v1/sessions/{session_id}/messages", headers=auth).status_code == 404


def test_users_cannot_see_each_others_sessions(client: TestClient, auth) -> None:
    chat = client.post("/api/v1/chat", headers=auth, json={"question": "private"}).json()
    other = _register_and_login(client, "bob")

    assert client.get("/api/v1/sessions", headers=other).json() == []
    assert (
        client.get(f"/api/v1/sessions/{chat['session_id']}/messages", headers=other).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/chat",
            headers=other,
            json={"question": "hi", "session_id": chat["session_id"]},
        ).status_code
        == 404
    )


# ----------------------------------------------------------------------- usage
def test_usage_endpoints(client: TestClient, auth) -> None:
    client.post("/api/v1/chat", headers=auth, json={"question": "one"})
    client.post("/api/v1/chat", headers=auth, json={"question": "two"})

    summary = client.get("/api/v1/usage/summary", headers=auth).json()
    daily = client.get("/api/v1/usage/daily?days=7", headers=auth).json()
    monthly = client.get("/api/v1/usage/monthly?months=3", headers=auth).json()

    assert summary["today"] == summary["this_month"] == summary["all_time"] == 30
    assert len(daily) == 7 and daily[-1]["total_tokens"] == 30 and daily[-1]["requests"] == 2
    assert len(monthly) == 3 and monthly[-1]["total_tokens"] == 30


def test_usage_only_counts_the_current_user(client: TestClient, auth) -> None:
    client.post("/api/v1/chat", headers=auth, json={"question": "one"})
    other = _register_and_login(client, "bob")

    assert client.get("/api/v1/usage/summary", headers=other).json()["all_time"] == 0


# ------------------------------------------------------------------- knowledge
def test_ingest_file_as_admin(client: TestClient, auth) -> None:
    response = client.post(
        "/api/v1/knowledge/ingest-file", headers=auth, json={"file_path": "doc.md"}
    )

    assert response.status_code == 200
    assert response.json()["result"]["chunks"] == 3


def test_knowledge_endpoints_are_admin_only(client: TestClient, auth) -> None:
    other = _register_and_login(client, "bob")  # second user => regular user

    response = client.post(
        "/api/v1/knowledge/ingest-file", headers=other, json={"file_path": "doc.md"}
    )

    assert response.status_code == 403


def test_ingest_file_rejects_traversal_and_missing(client: TestClient, auth) -> None:
    traversal = client.post(
        "/api/v1/knowledge/ingest-file", headers=auth, json={"file_path": "../secret.txt"}
    )
    missing = client.post(
        "/api/v1/knowledge/ingest-file", headers=auth, json={"file_path": "missing.md"}
    )

    assert (traversal.status_code, missing.status_code) == (400, 404)
