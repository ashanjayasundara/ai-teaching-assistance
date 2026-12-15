import pytest

from chatbot.core.exceptions import UnsafeSQLError
from chatbot.services.sql_guard import clean_sql, ensure_read_only


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("SELECT 1", "SELECT 1"),
        ("```sql\nSELECT 1;\n```", "SELECT 1;"),
        ("SQLQuery: SELECT 1", "SELECT 1"),
        ("  sql: select 1  ", "select 1"),
    ],
)
def test_clean_sql(raw: str, expected: str) -> None:
    assert clean_sql(raw) == expected


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELECT * FROM users;", "SELECT * FROM users"),
        ("  select 1  ", "select 1"),
        ("WITH t AS (SELECT 1) SELECT * FROM t", "WITH t AS (SELECT 1) SELECT * FROM t"),
    ],
)
def test_ensure_read_only_accepts_selects(sql: str, expected: str) -> None:
    assert ensure_read_only(sql) == expected


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "DROP TABLE users",
        "DELETE FROM users",
        "SELECT 1; DROP TABLE users",
        "UPDATE users SET name = 'x'",
        "selectivity_report",
    ],
)
def test_ensure_read_only_rejects_unsafe_sql(sql: str) -> None:
    with pytest.raises(UnsafeSQLError):
        ensure_read_only(sql)
