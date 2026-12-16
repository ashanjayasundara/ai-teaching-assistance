"""In-memory test doubles for repositories and models."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from chatbot.core.exceptions import ConflictError
from chatbot.domain import (
    ChatMessage,
    ChatSession,
    SessionUsage,
    TokenUsage,
    UsagePoint,
    UsageTotals,
    User,
)
from chatbot.services.chat_types import ChatResult as AnswerResult
from chatbot.services.chat_types import Completed, TokenChunk


def _now() -> datetime:
    return datetime.now(UTC)


class UsageChatModel(BaseChatModel):
    """Chat model that returns canned answers *with* usage metadata."""

    responses: list[str]
    input_tokens: int = 10
    output_tokens: int = 5
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "usage-fake"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        text = self.responses[self.calls % len(self.responses)]
        self.calls += 1
        message = AIMessage(
            content=text,
            usage_metadata={
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_tokens": self.input_tokens + self.output_tokens,
            },
            response_metadata={"model_name": "fake-model"},
        )
        return ChatResult(generations=[ChatGeneration(message=message)])


class FakeUserRepository:
    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}

    async def create(self, *, username: str, email: str, full_name: str, password_hash: str):
        for user in self.users.values():
            if user.username.lower() == username.lower():
                raise ConflictError("Username is already taken.")
            if user.email.lower() == email.lower():
                raise ConflictError("Email is already registered.")
        user = User(
            id=uuid.uuid4(),
            username=username,
            email=email,
            full_name=full_name,
            password_hash=password_hash,
            is_active=True,
            is_admin=not self.users,
            daily_token_limit=None,
            monthly_token_limit=None,
            created_at=_now(),
            last_login_at=None,
        )
        self.users[user.id] = user
        return user

    async def get(self, user_id):
        return self.users.get(user_id)

    async def get_by_login(self, login: str):
        login = login.lower()
        return next(
            (u for u in self.users.values() if login in (u.username.lower(), u.email.lower())),
            None,
        )

    async def update_profile(self, user_id, *, full_name, email):
        user = self.users.get(user_id)
        if user is None:
            return None
        updated = user.model_copy(
            update={
                "full_name": user.full_name if full_name is None else full_name,
                "email": user.email if email is None else email,
            }
        )
        self.users[user_id] = updated
        return updated

    async def update_password(self, user_id, password_hash: str) -> None:
        self.users[user_id] = self.users[user_id].model_copy(
            update={"password_hash": password_hash}
        )

    async def touch_last_login(self, user_id) -> None:
        self.users[user_id] = self.users[user_id].model_copy(update={"last_login_at": _now()})


class FakeChatRepository:
    """Mirrors ``ChatRepository`` and also records the token ledger."""

    def __init__(self) -> None:
        self.sessions: dict[uuid.UUID, ChatSession] = {}
        self.messages: dict[uuid.UUID, list[ChatMessage]] = {}
        self.ledger: list[dict] = []

    async def create_session(self, user_id, mode, title="New chat") -> ChatSession:
        session = ChatSession(
            id=uuid.uuid4(),
            user_id=user_id,
            title=title,
            mode=mode,
            created_at=_now(),
            updated_at=_now(),
        )
        self.sessions[session.id] = session
        self.messages[session.id] = []
        return session

    async def get_session(self, session_id, user_id):
        session = self.sessions.get(session_id)
        return session if session and session.user_id == user_id else None

    async def list_sessions(self, user_id, *, limit=50, offset=0):
        owned = [s for s in self.sessions.values() if s.user_id == user_id]
        return sorted(owned, key=lambda s: s.updated_at, reverse=True)[offset : offset + limit]

    async def rename_session(self, session_id, user_id, title):
        session = await self.get_session(session_id, user_id)
        if session is None:
            return None
        self.sessions[session_id] = session.model_copy(update={"title": title})
        return self.sessions[session_id]

    async def delete_session(self, session_id, user_id) -> bool:
        if await self.get_session(session_id, user_id) is None:
            return False
        del self.sessions[session_id]
        del self.messages[session_id]
        return True

    async def list_messages(self, session_id, *, limit=None):
        messages = self.messages.get(session_id, [])
        return messages[-limit:] if limit else list(messages)

    def _add(self, session_id, role, content, sources=(), usage: TokenUsage | None = None):
        usage = usage or TokenUsage()
        message = ChatMessage(
            id=uuid.uuid4(),
            session_id=session_id,
            role=role,
            content=content,
            sources=list(sources),
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
            created_at=_now(),
        )
        self.messages[session_id].append(message)
        return message

    async def add_user_message(self, session, content):
        message = self._add(session.id, "user", content)
        if self.sessions[session.id].title == "New chat":
            self.sessions[session.id] = self.sessions[session.id].model_copy(
                update={"title": content[:60]}
            )
        return message

    async def save_reply(self, session, *, content, sources, usage):
        message = self._add(session.id, "assistant", content, sources, usage)
        self.ledger.append(
            {
                "user_id": session.user_id,
                "session_id": session.id,
                "usage": usage,
                "date": _now().date(),
            }
        )
        return message


class FakeUsageRepository:
    def __init__(self, ledger: list[dict] | None = None) -> None:
        self.ledger = ledger if ledger is not None else []

    def _sum(self, user_id, predicate) -> int:
        return sum(
            r["usage"].total_tokens
            for r in self.ledger
            if r["user_id"] == user_id and predicate(r["date"])
        )

    async def totals(self, user_id, *, today: date) -> UsageTotals:
        return UsageTotals(
            today=self._sum(user_id, lambda d: d == today),
            this_month=self._sum(user_id, lambda d: (d.year, d.month) == (today.year, today.month)),
            all_time=self._sum(user_id, lambda d: True),
        )

    def _points(self, user_id, since: date, key) -> list[UsagePoint]:
        grouped: dict[date, list[TokenUsage]] = {}
        for record in self.ledger:
            if record["user_id"] == user_id and record["date"] >= since:
                grouped.setdefault(key(record["date"]), []).append(record["usage"])
        return [
            UsagePoint(
                period=period,
                prompt_tokens=sum(u.prompt_tokens for u in usages),
                completion_tokens=sum(u.completion_tokens for u in usages),
                total_tokens=sum(u.total_tokens for u in usages),
                requests=len(usages),
            )
            for period, usages in sorted(grouped.items())
        ]

    async def daily(self, user_id, *, since: date):
        return self._points(user_id, since, lambda d: d)

    async def monthly(self, user_id, *, since: date):
        return self._points(user_id, since, lambda d: d.replace(day=1))

    async def by_session(self, user_id, *, limit=50) -> list[SessionUsage]:
        return []


def days_ago(n: int) -> date:
    return _now().date() - timedelta(days=n)


class RecordingAnswerer:
    """Stands in for RagChatService / SQLChatService and records its inputs."""

    def __init__(self, answer: str = "the answer", tokens: int = 15) -> None:
        self.answer_text = answer
        self.usage = TokenUsage(prompt_tokens=tokens - 5, completion_tokens=5, model="m")
        self.seen_history: list = []

    async def answer(self, question, history, *, user_id) -> AnswerResult:
        self.seen_history = history
        return AnswerResult(self.answer_text, self.usage, ["doc.md"])

    async def stream(self, question, history, *, user_id):
        self.seen_history = history
        yield TokenChunk(self.answer_text[:3])
        yield TokenChunk(self.answer_text[3:])
        yield Completed(AnswerResult(self.answer_text, self.usage, ["doc.md"]))
