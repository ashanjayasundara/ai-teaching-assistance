import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from chatbot.app import create_app
from chatbot.core.config import Settings
from chatbot.core.exceptions import UnsafeSQLError
from chatbot.schemas.document import IndexedDocument
from chatbot.services.document_paths import DocumentPathResolver


class FakeRag:
    async def answer(self, question: str, user_id: str) -> str:
        return f"answer to {question}"

    async def stream(self, question: str, user_id: str):
        for token in ("hel", "lo"):
            yield token


class FakeSQL:
    async def answer(self, question: str, user_id: str) -> str:
        if "drop" in question:
            raise UnsafeSQLError("Only SELECT queries are allowed.")
        return "sql answer"


class FakeIndex:
    def index_file(self, path: Path, source: str, *, replace: bool = False, **_):
        return IndexedDocument(source=source, chunks=3, file_hash="abc")


class FakeContainer:
    def __init__(self, root: Path, *, with_sql: bool = True) -> None:
        self.rag_service = FakeRag()
        self.sql_service = FakeSQL() if with_sql else None
        self.index_service = FakeIndex()
        self.path_resolver = DocumentPathResolver(root)

    async def close(self) -> None:
        pass


def _client(root: Path, **kwargs) -> TestClient:
    async def factory(_: Settings) -> FakeContainer:
        return FakeContainer(root, **kwargs)

    return TestClient(create_app(Settings(_env_file=None), factory))


@pytest.fixture
def client(tmp_path: Path):
    (tmp_path / "doc.md").write_text("hello")
    with _client(tmp_path) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "healthy"


def test_chat(client: TestClient) -> None:
    response = client.post("/api/v1/chat", json={"question": "hi", "user_id": "u1"})

    assert response.status_code == 200
    assert response.json() == {"answer": "answer to hi"}


def test_chat_validates_input(client: TestClient) -> None:
    response = client.post("/api/v1/chat", json={"question": "", "user_id": "u1"})

    assert response.status_code == 422


def test_chat_stream(client: TestClient) -> None:
    response = client.post("/api/v1/chat/stream", json={"question": "hi", "user_id": "u1"})

    events = [
        line.removeprefix("data: ")
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    assert events[-1] == "[DONE]"
    tokens = [json.loads(e)["content"] for e in events[:-1]]
    assert tokens == ["hel", "lo"]


def test_sql_chat(client: TestClient) -> None:
    response = client.post("/api/v1/chat-marketing", json={"question": "count", "user_id": "u1"})

    assert response.json() == {"answer": "sql answer"}


def test_sql_chat_unsafe_query_maps_to_422(client: TestClient) -> None:
    response = client.post("/api/v1/chat-marketing", json={"question": "drop it", "user_id": "u1"})

    assert response.status_code == 422


def test_sql_chat_disabled_returns_503(tmp_path: Path) -> None:
    with _client(tmp_path, with_sql=False) as client:
        response = client.post(
            "/api/v1/chat-marketing", json={"question": "count", "user_id": "u1"}
        )

    assert response.status_code == 503


def test_ingest_file(client: TestClient) -> None:
    response = client.post("/api/v1/knowledge/ingest-file", json={"file_path": "doc.md"})

    assert response.status_code == 200
    assert response.json()["result"]["chunks"] == 3


def test_ingest_file_rejects_traversal(client: TestClient) -> None:
    response = client.post("/api/v1/knowledge/ingest-file", json={"file_path": "../secret.txt"})

    assert response.status_code == 400


def test_ingest_file_not_found(client: TestClient) -> None:
    response = client.post("/api/v1/knowledge/ingest-file", json={"file_path": "missing.md"})

    assert response.status_code == 404
