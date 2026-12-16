"""Orchestrates a chat turn: session, history, quota, answer, persistence."""

import logging
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from chatbot.core.exceptions import (
    FeatureUnavailableError,
    QuotaExceededError,
    ResourceNotFoundError,
)
from chatbot.domain import ChatMessage, ChatMode, ChatSession, User
from chatbot.repositories.chat import ChatRepository
from chatbot.repositories.usage import UsageRepository
from chatbot.services.chat_types import (
    ChatReply,
    ChatResult,
    Completed,
    ConversationEvent,
    SessionReady,
    TokenChunk,
)
from chatbot.services.prompts import EMPTY_ANSWER_MESSAGE
from chatbot.services.rag_chat_service import RagChatService
from chatbot.services.sql_chat_service import SQLChatService

logger = logging.getLogger(__name__)


class ConversationService:
    def __init__(
        self,
        chats: ChatRepository,
        usage: UsageRepository,
        rag: RagChatService,
        sql: SQLChatService | None,
        *,
        history_max_messages: int = 10,
        history_max_chars: int = 2000,
        default_daily_limit: int = 0,
        default_monthly_limit: int = 0,
    ) -> None:
        self._chats = chats
        self._usage = usage
        self._rag = rag
        self._sql = sql
        self._history_max_messages = history_max_messages
        self._history_max_chars = history_max_chars
        self._default_daily_limit = default_daily_limit
        self._default_monthly_limit = default_monthly_limit

    async def ask(
        self, user: User, *, question: str, session_id: UUID | None, mode: ChatMode
    ) -> ChatReply:
        session, history = await self._begin(user, question, session_id, mode)
        result = await self._service_for(session.mode).answer(
            question, history, user_id=str(user.id)
        )
        return await self._save(session, result)

    async def stream(
        self, user: User, *, question: str, session_id: UUID | None, mode: ChatMode
    ) -> AsyncIterator[ConversationEvent]:
        """Yield ``SessionReady``, then ``TokenChunk``s, then the saved ``ChatReply``."""
        session, history = await self._begin(user, question, session_id, mode)
        yield SessionReady(session_id=session.id, title=session.title)

        service = self._service_for(session.mode)
        async for event in service.stream(question, history, user_id=str(user.id)):
            if isinstance(event, TokenChunk):
                yield event
            elif isinstance(event, Completed):
                yield await self._save(session, event.result)

    # ------------------------------------------------------------------ steps
    async def _begin(
        self, user: User, question: str, session_id: UUID | None, mode: ChatMode
    ) -> tuple[ChatSession, list[BaseMessage]]:
        existing: ChatSession | None = None
        if session_id is not None:
            existing = await self._chats.get_session(session_id, user.id)
            if existing is None:
                raise ResourceNotFoundError("Chat session not found.")
            mode = existing.mode

        self._service_for(mode)  # fail early if the mode is unavailable
        await self._enforce_quota(user)

        session = existing or await self._chats.create_session(user.id, mode)

        # Load history *before* storing the new question so it isn't duplicated.
        recent = (
            await self._chats.list_messages(session.id, limit=self._history_max_messages)
            if existing and self._history_max_messages
            else []
        )
        await self._chats.add_user_message(session, question)
        if existing is None:
            session = await self._chats.get_session(session.id, user.id) or session

        return session, self._to_langchain(recent)

    async def _save(self, session: ChatSession, result: ChatResult) -> ChatReply:
        # Tokens were spent either way, so record the turn even if the answer is empty.
        answer = result.answer if result.answer.strip() else EMPTY_ANSWER_MESSAGE
        result = replace(result, answer=answer)
        message = await self._chats.save_reply(
            session, content=result.answer, sources=result.sources, usage=result.usage
        )
        logger.info(
            "Reply saved: session=%s tokens=%d (estimated=%s)",
            session.id,
            result.usage.total_tokens,
            result.usage.estimated,
        )
        return ChatReply(
            session_id=session.id,
            message_id=message.id,
            answer=result.answer,
            usage=result.usage,
            sources=result.sources,
        )

    def _service_for(self, mode: ChatMode) -> RagChatService | SQLChatService:
        if mode == "sql":
            if self._sql is None:
                raise FeatureUnavailableError("SQL chat is not configured on this server.")
            return self._sql
        return self._rag

    async def _enforce_quota(self, user: User) -> None:
        daily_limit = self._limit(user.daily_token_limit, self._default_daily_limit)
        monthly_limit = self._limit(user.monthly_token_limit, self._default_monthly_limit)
        if not daily_limit and not monthly_limit:
            return

        totals = await self._usage.totals(user.id, today=datetime.now(UTC).date())
        if daily_limit and totals.today >= daily_limit:
            raise QuotaExceededError(f"Daily token limit of {daily_limit:,} reached.")
        if monthly_limit and totals.this_month >= monthly_limit:
            raise QuotaExceededError(f"Monthly token limit of {monthly_limit:,} reached.")

    @staticmethod
    def _limit(user_limit: int | None, default: int) -> int:
        return default if user_limit is None else user_limit

    def _to_langchain(self, messages: list[ChatMessage]) -> list[BaseMessage]:
        converted: list[BaseMessage] = []
        for message in messages:
            content = message.content[: self._history_max_chars]
            converted.append(
                HumanMessage(content=content)
                if message.role == "user"
                else AIMessage(content=content)
            )
        return converted
