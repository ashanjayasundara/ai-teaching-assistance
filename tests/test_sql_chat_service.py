from contextlib import asynccontextmanager

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage

from chatbot.core.exceptions import UnsafeSQLError
from chatbot.services.chat_types import Completed, TokenChunk
from chatbot.services.sql_chat_service import SQLChatService


class FakeConnection:
    def __init__(self, pool: "FakePool") -> None:
        self._pool = pool

    @asynccontextmanager
    async def transaction(self, readonly: bool = False):
        self._pool.readonly_flags.append(readonly)
        yield

    async def fetch(self, sql: str, timeout: float | None = None):  # noqa: ASYNC109
        self._pool.queries.append(sql)
        if "information_schema" in sql:
            return [
                {"table_name": "orders", "column_name": "id", "data_type": "integer"},
                {"table_name": "orders", "column_name": "total", "data_type": "numeric"},
            ]
        return self._pool.rows


class FakePool:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows
        self.queries: list[str] = []
        self.readonly_flags: list[bool] = []

    @asynccontextmanager
    async def acquire(self):
        yield FakeConnection(self)


def _service(pool: FakePool, sql: str, max_rows: int = 200) -> SQLChatService:
    llm = FakeListChatModel(responses=["orders table", sql, "There are 2 orders."])
    return SQLChatService(llm, pool, max_rows=max_rows)  # type: ignore[arg-type]


@pytest.mark.anyio
async def test_answer_runs_read_only_query() -> None:
    pool = FakePool(rows=[{"count": 2}])
    service = _service(pool, "```sql\nSELECT count(*) FROM orders;\n```")

    result = await service.answer("How many orders?", [], user_id="u1")

    assert result.answer == "There are 2 orders."
    assert result.sources == ["SQL: SELECT count(*) FROM orders;"]
    assert pool.queries[-1] == "SELECT count(*) FROM orders"
    assert pool.readonly_flags == [True]
    assert result.usage.total_tokens > 0


@pytest.mark.anyio
async def test_follow_up_is_rewritten_before_sql_generation() -> None:
    pool = FakePool(rows=[{"n": 1}])
    llm = FakeListChatModel(
        responses=["How many orders in March?", "orders table", "SELECT 1", "One order."]
    )
    service = SQLChatService(llm, pool)  # type: ignore[arg-type]
    history = [HumanMessage("How many orders?"), AIMessage("There are 2 orders.")]

    result = await service.answer("and in March?", history, user_id="u1")

    assert result.answer == "One order."
    # The 4 canned responses were consumed in order: rewrite, tables, SQL, answer.
    assert pool.queries[-1] == "SELECT 1"


@pytest.mark.anyio
async def test_stream_yields_answer_tokens_then_completed() -> None:
    pool = FakePool(rows=[{"count": 2}])
    service = _service(pool, "SELECT count(*) FROM orders")

    events = [e async for e in service.stream("How many orders?", [], user_id="u1")]

    assert "".join(e.text for e in events if isinstance(e, TokenChunk)) == "There are 2 orders."
    assert isinstance(events[-1], Completed)
    assert events[-1].result.answer == "There are 2 orders."


@pytest.mark.anyio
async def test_unsafe_sql_is_rejected_before_execution() -> None:
    pool = FakePool(rows=[])
    service = _service(pool, "DROP TABLE orders")

    with pytest.raises(UnsafeSQLError):
        await service.answer("Delete everything", [], user_id="u1")

    assert all("DROP" not in query for query in pool.queries)
    assert pool.readonly_flags == []


@pytest.mark.anyio
async def test_application_tables_are_off_limits() -> None:
    pool = FakePool(rows=[])
    service = _service(pool, "SELECT password_hash FROM chatbot_app.users")

    with pytest.raises(UnsafeSQLError):
        await service.answer("Show password hashes", [], user_id="u1")

    assert pool.readonly_flags == []


@pytest.mark.anyio
async def test_schema_is_cached_between_calls() -> None:
    pool = FakePool(rows=[{"n": 1}])
    llm = FakeListChatModel(responses=["t", "SELECT 1", "a", "t", "SELECT 1", "b"])
    service = SQLChatService(llm, pool)  # type: ignore[arg-type]

    await service.answer("q1", [], user_id="u")
    await service.answer("q2", [], user_id="u")

    assert len([q for q in pool.queries if "information_schema" in q]) == 1


@pytest.mark.anyio
async def test_rows_are_truncated() -> None:
    pool = FakePool(rows=[{"n": i} for i in range(10)])
    service = _service(pool, "SELECT n FROM t", max_rows=3)

    assert len(await service._execute("SELECT n FROM t")) == 3
