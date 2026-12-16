"""Helpers for cleaning and validating LLM-generated SQL.

This is a first line of defence only. Queries are *also* executed inside a
read-only transaction; the database role used should be read-only as well.
"""

import re

from chatbot.core.exceptions import UnsafeSQLError

_CODE_FENCE = re.compile(r"```(?:sql)?", re.IGNORECASE)
_PREFIX = re.compile(r"^(?:SQLQuery|SQL)\s*:\s*", re.IGNORECASE)
_READ_ONLY_START = re.compile(r"^(?:select|with)\b", re.IGNORECASE)
# Users, password hashes and chat history live here; SQL chat must never read them.
_APP_SCHEMA = re.compile(r"\bchatbot_app\b", re.IGNORECASE)


def clean_sql(raw: str) -> str:
    """Strip markdown fences and ``SQLQuery:`` style prefixes from model output."""
    sql = _CODE_FENCE.sub("", raw).strip()
    return _PREFIX.sub("", sql).strip()


def ensure_read_only(sql: str) -> str:
    """Return ``sql`` without a trailing semicolon, or raise ``UnsafeSQLError``."""
    statement = sql.strip().rstrip(";").strip()

    if not statement:
        raise UnsafeSQLError("The generated SQL query is empty.")
    if ";" in statement:
        raise UnsafeSQLError("Multiple SQL statements are not allowed.")
    if not _READ_ONLY_START.match(statement):
        raise UnsafeSQLError("Only SELECT queries are allowed.")
    if _APP_SCHEMA.search(statement):
        raise UnsafeSQLError("Access to application tables is not allowed.")

    return statement
