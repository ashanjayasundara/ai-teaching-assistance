from contextlib import asynccontextmanager

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from chatbot.core.exceptions import UnsafeSQLError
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

    answer = await service.answer("How many orders?", "u1")

    assert answer == "There are 2 orders."
    assert pool.queries[-1] == "SELECT count(*) FROM orders"
    assert pool.readonly_flags == [True]


@pytest.mark.anyio
async def test_unsafe_sql_is_rejected_before_execution() -> None:
    pool = FakePool(rows=[])
    service = _service(pool, "DROP TABLE orders")

    with pytest.raises(UnsafeSQLError):
        await service.answer("Delete everything", "u1")

    assert all("DROP" not in query for query in pool.queries)
    assert pool.readonly_flags == []


@pytest.mark.anyio
async def test_schema_is_cached_between_calls() -> None:
    pool = FakePool(rows=[{"n": 1}])
    llm = FakeListChatModel(responses=["t", "SELECT 1", "a", "t", "SELECT 1", "b"])
    service = SQLChatService(llm, pool)  # type: ignore[arg-type]

    await service.answer("q1", "u")
    await service.answer("q2", "u")

    schema_queries = [q for q in pool.queries if "information_schema" in q]
    assert len(schema_queries) == 1


@pytest.mark.anyio
async def test_rows_are_truncated() -> None:
    pool = FakePool(rows=[{"n": i} for i in range(10)])
    service = _service(pool, "SELECT n FROM t", max_rows=3)

    rows = await service._execute("SELECT n FROM t")

    assert len(rows) == 3
