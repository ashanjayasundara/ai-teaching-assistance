"""Natural-language questions answered by generating and running read-only SQL."""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator

import asyncpg
from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda

from chatbot.services import sql_guard
from chatbot.services.chat_types import ChatResult, Completed, StreamEvent, TokenChunk
from chatbot.services.prompts import (
    SQL_ANSWER_PROMPT,
    SQL_GENERATION_PROMPT,
    TABLE_SELECTION_PROMPT,
)
from chatbot.services.question_rewriter import QuestionRewriter
from chatbot.services.token_tracking import new_usage_handler, usage_from_handler

logger = logging.getLogger(__name__)

_SCHEMA_QUERY = """
    SELECT table_name, column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
    ORDER BY table_name, ordinal_position
"""


class SQLChatService:
    def __init__(
        self,
        llm: BaseChatModel,
        pool: asyncpg.Pool,
        *,
        query_timeout: float = 15.0,
        max_rows: int = 200,
        schema_cache_seconds: int = 300,
    ) -> None:
        self._pool = pool
        self._query_timeout = query_timeout
        self._max_rows = max_rows
        self._schema_cache_seconds = schema_cache_seconds
        self._schema: str | None = None
        self._schema_loaded_at = 0.0
        self._schema_lock = asyncio.Lock()

        parser = StrOutputParser()
        self._rewriter = QuestionRewriter(llm)
        self._select_tables = TABLE_SELECTION_PROMPT | llm | parser
        self._generate_sql = (
            SQL_GENERATION_PROMPT | llm | parser | RunnableLambda(sql_guard.clean_sql)
        )
        self._generate_answer = SQL_ANSWER_PROMPT | llm | parser

    async def answer(
        self, question: str, history: list[BaseMessage], *, user_id: str
    ) -> ChatResult:
        handler = new_usage_handler()
        config = {"callbacks": [handler]}
        standalone, sql, answer_input = await self._run_query_steps(
            question, history, user_id, config
        )

        answer = await self._generate_answer.ainvoke(answer_input, config=config)
        return self._result(handler, standalone, sql, answer_input, answer)

    async def stream(
        self, question: str, history: list[BaseMessage], *, user_id: str
    ) -> AsyncIterator[StreamEvent]:
        """Run the query steps, then stream the natural-language answer."""
        handler = new_usage_handler()
        config = {"callbacks": [handler]}
        standalone, sql, answer_input = await self._run_query_steps(
            question, history, user_id, config
        )

        parts: list[str] = []
        async for token in self._generate_answer.astream(answer_input, config=config):
            if token:
                parts.append(token)
                yield TokenChunk(token)

        yield Completed(self._result(handler, standalone, sql, answer_input, "".join(parts)))

    # ------------------------------------------------------------------ steps
    async def _run_query_steps(
        self, question: str, history: list[BaseMessage], user_id: str, config: dict
    ) -> tuple[str, str, dict]:
        logger.info("SQL chat question from user=%s", user_id)
        standalone = await self._rewriter.rewrite(question, history, config)

        full_schema = await self._get_schema()
        relevant_schema = await self._select_tables.ainvoke(
            {"schema": full_schema, "question": standalone}, config=config
        )
        sql = await self._generate_sql.ainvoke(
            {"schema": relevant_schema, "question": standalone}, config=config
        )
        logger.info("Generated SQL: %s", sql)

        rows = await self._execute(sql)
        answer_input = {
            "question": standalone,
            "sql": sql,
            "rows": json.dumps(rows, default=str),
            "history": history,
        }
        return standalone, sql, answer_input

    @staticmethod
    def _result(
        handler: UsageMetadataCallbackHandler,
        standalone: str,
        sql: str,
        answer_input: dict,
        answer: str,
    ) -> ChatResult:
        usage = usage_from_handler(
            handler,
            prompt_text=f"{standalone}\n{answer_input['rows']}",
            completion_text=f"{sql}\n{answer}",
        )
        return ChatResult(answer=answer, usage=usage, sources=[f"SQL: {sql}"])

    async def _execute(self, sql: str) -> list[dict]:
        statement = sql_guard.ensure_read_only(sql)

        async with self._pool.acquire() as conn, conn.transaction(readonly=True):
            records = await conn.fetch(statement, timeout=self._query_timeout)

        return [dict(record) for record in records[: self._max_rows]]

    async def _get_schema(self) -> str:
        async with self._schema_lock:
            age = time.monotonic() - self._schema_loaded_at
            if self._schema is None or age > self._schema_cache_seconds:
                self._schema = await self._load_schema()
                self._schema_loaded_at = time.monotonic()
            return self._schema

    async def _load_schema(self) -> str:
        async with self._pool.acquire() as conn:
            records = await conn.fetch(_SCHEMA_QUERY)

        tables: dict[str, list[str]] = {}
        for record in records:
            tables.setdefault(record["table_name"], []).append(
                f"{record['column_name']} ({record['data_type']})"
            )

        return "\n".join(
            f"Table: {table}\nColumns: {', '.join(columns)}" for table, columns in tables.items()
        )
