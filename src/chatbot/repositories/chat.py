"""Persistence for chat sessions, messages and the token-usage ledger (writes)."""

from uuid import UUID

import asyncpg

from chatbot.db.migrate import SCHEMA
from chatbot.domain import ChatMessage, ChatMode, ChatSession, TokenUsage

_SESSIONS = f"{SCHEMA}.chat_sessions"
_MESSAGES = f"{SCHEMA}.chat_messages"
_USAGE = f"{SCHEMA}.token_usage"

DEFAULT_TITLE = "New chat"


class ChatRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    # --------------------------------------------------------------- sessions
    async def create_session(
        self, user_id: UUID, mode: ChatMode, title: str = DEFAULT_TITLE
    ) -> ChatSession:
        record = await self._pool.fetchrow(
            f"INSERT INTO {_SESSIONS} (user_id, mode, title) VALUES ($1, $2, $3) RETURNING *",
            user_id,
            mode,
            title,
        )
        return ChatSession(**record)

    async def get_session(self, session_id: UUID, user_id: UUID) -> ChatSession | None:
        record = await self._pool.fetchrow(
            f"SELECT * FROM {_SESSIONS} WHERE id = $1 AND user_id = $2", session_id, user_id
        )
        return ChatSession(**record) if record else None

    async def list_sessions(
        self, user_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> list[ChatSession]:
        records = await self._pool.fetch(
            f"""
            SELECT * FROM {_SESSIONS}
            WHERE user_id = $1
            ORDER BY updated_at DESC
            LIMIT $2 OFFSET $3
            """,
            user_id,
            limit,
            offset,
        )
        return [ChatSession(**record) for record in records]

    async def rename_session(
        self, session_id: UUID, user_id: UUID, title: str
    ) -> ChatSession | None:
        record = await self._pool.fetchrow(
            f"""
            UPDATE {_SESSIONS} SET title = $3
            WHERE id = $1 AND user_id = $2
            RETURNING *
            """,
            session_id,
            user_id,
            title,
        )
        return ChatSession(**record) if record else None

    async def delete_session(self, session_id: UUID, user_id: UUID) -> bool:
        status = await self._pool.execute(
            f"DELETE FROM {_SESSIONS} WHERE id = $1 AND user_id = $2", session_id, user_id
        )
        return status.endswith(" 1")

    # --------------------------------------------------------------- messages
    async def list_messages(
        self, session_id: UUID, *, limit: int | None = None
    ) -> list[ChatMessage]:
        """Messages oldest-first. With ``limit``, the *most recent* ``limit`` messages."""
        records = await self._pool.fetch(
            f"""
            SELECT * FROM (
                SELECT * FROM {_MESSAGES}
                WHERE session_id = $1
                ORDER BY created_at DESC, id
                LIMIT $2
            ) AS recent
            ORDER BY created_at ASC, id
            """,
            session_id,
            limit,
        )
        return [ChatMessage(**record) for record in records]

    async def add_user_message(self, session: ChatSession, content: str) -> ChatMessage:
        async with self._pool.acquire() as conn, conn.transaction():
            record = await conn.fetchrow(
                f"""
                INSERT INTO {_MESSAGES} (session_id, role, content)
                VALUES ($1, 'user', $2)
                RETURNING *
                """,
                session.id,
                content,
            )
            # The first question names an untitled session.
            title = content.strip().replace("\n", " ")[:60] or DEFAULT_TITLE
            await conn.execute(
                f"""
                UPDATE {_SESSIONS}
                SET updated_at = now(),
                    title = CASE WHEN title = $2 THEN $3 ELSE title END
                WHERE id = $1
                """,
                session.id,
                DEFAULT_TITLE,
                title,
            )
        return ChatMessage(**record)

    async def save_reply(
        self,
        session: ChatSession,
        *,
        content: str,
        sources: list[str],
        usage: TokenUsage,
    ) -> ChatMessage:
        """Store the assistant message and its token usage atomically."""
        async with self._pool.acquire() as conn, conn.transaction():
            record = await conn.fetchrow(
                f"""
                INSERT INTO {_MESSAGES}
                    (session_id, role, content, sources,
                     prompt_tokens, completion_tokens, total_tokens)
                VALUES ($1, 'assistant', $2, $3, $4, $5, $6)
                RETURNING *
                """,
                session.id,
                content,
                sources,
                usage.prompt_tokens,
                usage.completion_tokens,
                usage.total_tokens,
            )
            await conn.execute(
                f"""
                INSERT INTO {_USAGE}
                    (user_id, session_id, message_id, model,
                     prompt_tokens, completion_tokens, total_tokens, estimated)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                session.user_id,
                session.id,
                record["id"],
                usage.model,
                usage.prompt_tokens,
                usage.completion_tokens,
                usage.total_tokens,
                usage.estimated,
            )
            await conn.execute(
                f"UPDATE {_SESSIONS} SET updated_at = now() WHERE id = $1", session.id
            )
        return ChatMessage(**record)
