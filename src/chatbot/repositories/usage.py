"""Read-side queries over the token-usage ledger. All dates are UTC."""

from datetime import date
from uuid import UUID

import asyncpg

from chatbot.db.migrate import SCHEMA
from chatbot.domain import SessionUsage, UsagePoint, UsageTotals

_USAGE = f"{SCHEMA}.token_usage"
_SESSIONS = f"{SCHEMA}.chat_sessions"

_SUMS = """
    COALESCE(SUM(u.prompt_tokens), 0)::bigint     AS prompt_tokens,
    COALESCE(SUM(u.completion_tokens), 0)::bigint AS completion_tokens,
    COALESCE(SUM(u.total_tokens), 0)::bigint      AS total_tokens,
    COUNT(*)                                      AS requests
"""


class UsageRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def totals(self, user_id: UUID, *, today: date) -> UsageTotals:
        record = await self._pool.fetchrow(
            f"""
            SELECT
                COALESCE(SUM(total_tokens) FILTER (WHERE usage_date = $2), 0)::bigint AS today,
                COALESCE(SUM(total_tokens)
                    FILTER (WHERE usage_date >= date_trunc('month', $2::date)::date), 0)::bigint
                    AS this_month,
                COALESCE(SUM(total_tokens), 0)::bigint AS all_time
            FROM {_USAGE}
            WHERE user_id = $1
            """,
            user_id,
            today,
        )
        return UsageTotals(**record)

    async def daily(self, user_id: UUID, *, since: date) -> list[UsagePoint]:
        records = await self._pool.fetch(
            f"""
            SELECT u.usage_date AS period, {_SUMS}
            FROM {_USAGE} u
            WHERE u.user_id = $1 AND u.usage_date >= $2
            GROUP BY u.usage_date
            ORDER BY u.usage_date
            """,
            user_id,
            since,
        )
        return [UsagePoint(**record) for record in records]

    async def monthly(self, user_id: UUID, *, since: date) -> list[UsagePoint]:
        records = await self._pool.fetch(
            f"""
            SELECT date_trunc('month', u.usage_date)::date AS period, {_SUMS}
            FROM {_USAGE} u
            WHERE u.user_id = $1 AND u.usage_date >= $2
            GROUP BY 1
            ORDER BY 1
            """,
            user_id,
            since,
        )
        return [UsagePoint(**record) for record in records]

    async def by_session(self, user_id: UUID, *, limit: int = 50) -> list[SessionUsage]:
        records = await self._pool.fetch(
            f"""
            SELECT s.id AS session_id, s.title, s.mode, {_SUMS},
                   MAX(u.created_at) AS last_used_at
            FROM {_USAGE} u
            JOIN {_SESSIONS} s ON s.id = u.session_id
            WHERE u.user_id = $1
            GROUP BY s.id, s.title, s.mode
            ORDER BY MAX(u.created_at) DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )
        return [SessionUsage(**record) for record in records]
