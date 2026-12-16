import uuid

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from chatbot.core.exceptions import (
    FeatureUnavailableError,
    QuotaExceededError,
    ResourceNotFoundError,
)
from chatbot.domain import User
from chatbot.services.chat_types import ChatReply, SessionReady, TokenChunk
from chatbot.services.conversation_service import ConversationService
from chatbot.services.prompts import EMPTY_ANSWER_MESSAGE
from fakes import FakeChatRepository, FakeUsageRepository, RecordingAnswerer


def _user(**overrides) -> User:
    from datetime import UTC, datetime

    fields = {
        "id": uuid.uuid4(),
        "username": "ann",
        "email": "ann@example.com",
        "full_name": "Ann",
        "password_hash": "x",
        "is_active": True,
        "is_admin": False,
        "daily_token_limit": None,
        "monthly_token_limit": None,
        "created_at": datetime.now(UTC),
        "last_login_at": None,
    }
    return User(**{**fields, **overrides})


@pytest.fixture
def chats() -> FakeChatRepository:
    return FakeChatRepository()


def _service(chats, rag=None, sql=None, **kwargs) -> ConversationService:
    return ConversationService(
        chats,  # type: ignore[arg-type]
        FakeUsageRepository(chats.ledger),  # type: ignore[arg-type]
        rag or RecordingAnswerer(),  # type: ignore[arg-type]
        sql,  # type: ignore[arg-type]
        **kwargs,
    )


@pytest.mark.anyio
async def test_new_question_creates_session_and_records_usage(chats) -> None:
    user = _user()
    service = _service(chats)

    reply = await service.ask(user, question="What is X?", session_id=None, mode="rag")

    assert isinstance(reply, ChatReply)
    session = chats.sessions[reply.session_id]
    assert session.title == "What is X?"
    assert [m.role for m in chats.messages[session.id]] == ["user", "assistant"]
    assert chats.messages[session.id][1].total_tokens == 15
    assert chats.ledger[0]["usage"].total_tokens == 15


@pytest.mark.anyio
async def test_follow_up_receives_prior_messages_as_history(chats) -> None:
    user, rag = _user(), RecordingAnswerer()
    service = _service(chats, rag)
    first = await service.ask(user, question="What is X?", session_id=None, mode="rag")
    assert rag.seen_history == []  # nothing before the first question

    await service.ask(user, question="and Y?", session_id=first.session_id, mode="rag")

    assert rag.seen_history == [HumanMessage("What is X?"), AIMessage("the answer")]


@pytest.mark.anyio
async def test_history_is_limited_and_truncated(chats) -> None:
    user, rag = _user(), RecordingAnswerer(answer="a" * 50)
    service = _service(chats, rag, history_max_messages=2, history_max_chars=10)
    reply = await service.ask(user, question="q1", session_id=None, mode="rag")
    await service.ask(user, question="q2", session_id=reply.session_id, mode="rag")

    await service.ask(user, question="q3", session_id=reply.session_id, mode="rag")

    assert len(rag.seen_history) == 2  # most recent two messages only
    assert all(len(m.content) <= 10 for m in rag.seen_history)


@pytest.mark.anyio
async def test_other_users_session_is_not_accessible(chats) -> None:
    owner, intruder = _user(), _user(username="eve")
    session = await chats.create_session(owner.id, "rag")

    with pytest.raises(ResourceNotFoundError):
        await _service(chats).ask(intruder, question="hi", session_id=session.id, mode="rag")


@pytest.mark.anyio
async def test_existing_session_keeps_its_mode(chats) -> None:
    user, rag, sql = _user(), RecordingAnswerer("rag"), RecordingAnswerer("sql")
    service = _service(chats, rag, sql)
    session = await chats.create_session(user.id, "sql")

    reply = await service.ask(user, question="count?", session_id=session.id, mode="rag")

    assert reply.answer == "sql"


@pytest.mark.anyio
async def test_sql_mode_unavailable(chats) -> None:
    with pytest.raises(FeatureUnavailableError):
        await _service(chats, sql=None).ask(_user(), question="q", session_id=None, mode="sql")

    assert chats.sessions == {}  # no empty session left behind


@pytest.mark.anyio
async def test_daily_quota_blocks_new_questions(chats) -> None:
    user = _user(daily_token_limit=20)
    service = _service(chats)
    reply = await service.ask(user, question="q1", session_id=None, mode="rag")  # uses 15
    await service.ask(user, question="q2", session_id=reply.session_id, mode="rag")  # now 30

    with pytest.raises(QuotaExceededError, match="Daily"):
        await service.ask(user, question="q3", session_id=reply.session_id, mode="rag")


@pytest.mark.anyio
async def test_default_monthly_quota_applies_when_user_has_none(chats) -> None:
    user = _user()
    service = _service(chats, default_monthly_limit=10)
    await service.ask(user, question="q1", session_id=None, mode="rag")

    with pytest.raises(QuotaExceededError, match="Monthly"):
        await service.ask(user, question="q2", session_id=None, mode="rag")


@pytest.mark.anyio
async def test_user_limit_of_zero_means_unlimited(chats) -> None:
    user = _user(daily_token_limit=0)
    service = _service(chats, default_daily_limit=1)

    await service.ask(user, question="q1", session_id=None, mode="rag")
    await service.ask(user, question="q2", session_id=None, mode="rag")  # no QuotaExceededError


@pytest.mark.anyio
async def test_empty_answer_is_replaced_but_tokens_are_still_recorded(chats) -> None:
    service = _service(chats, RecordingAnswerer(answer="  "))

    reply = await service.ask(_user(), question="q", session_id=None, mode="rag")

    assert reply.answer == EMPTY_ANSWER_MESSAGE
    assert chats.ledger[0]["usage"].total_tokens == 15


@pytest.mark.anyio
async def test_stream_emits_session_tokens_then_saved_reply(chats) -> None:
    service = _service(chats)

    events = [
        e async for e in service.stream(_user(), question="What is X?", session_id=None, mode="rag")
    ]

    assert isinstance(events[0], SessionReady)
    assert [e.text for e in events if isinstance(e, TokenChunk)] == ["the", " answer"]
    final = events[-1]
    assert isinstance(final, ChatReply)
    assert final.session_id == events[0].session_id
    assert chats.messages[final.session_id][-1].content == "the answer"
