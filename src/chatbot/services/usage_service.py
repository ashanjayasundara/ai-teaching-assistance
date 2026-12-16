"""Token usage reporting (session, daily and monthly) and quota status."""

from datetime import UTC, date, datetime, timedelta

from chatbot.domain import SessionUsage, UsagePoint, UsageTotals, User
from chatbot.repositories.usage import UsageRepository


def _month_start(day: date, months_back: int = 0) -> date:
    index = day.year * 12 + (day.month - 1) - months_back
    return date(index // 12, index % 12 + 1, 1)


def _fill(points: list[UsagePoint], periods: list[date]) -> list[UsagePoint]:
    """Return one point per period, with zeros where there was no usage."""
    by_period = {point.period: point for point in points}
    empty = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "requests": 0}
    return [by_period.get(p) or UsagePoint(period=p, **empty) for p in periods]


class UsageService:
    def __init__(
        self,
        usage: UsageRepository,
        *,
        default_daily_limit: int = 0,
        default_monthly_limit: int = 0,
    ) -> None:
        self._usage = usage
        self._default_daily_limit = default_daily_limit
        self._default_monthly_limit = default_monthly_limit

    @staticmethod
    def _today() -> date:
        return datetime.now(UTC).date()

    async def summary(self, user: User) -> tuple[UsageTotals, int, int]:
        """Return ``(totals, daily_limit, monthly_limit)``; a limit of 0 means unlimited."""
        totals = await self._usage.totals(user.id, today=self._today())
        daily = self._pick(user.daily_token_limit, self._default_daily_limit)
        monthly = self._pick(user.monthly_token_limit, self._default_monthly_limit)
        return totals, daily, monthly

    async def daily(self, user: User, days: int) -> list[UsagePoint]:
        today = self._today()
        periods = [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]
        points = await self._usage.daily(user.id, since=periods[0])
        return _fill(points, periods)

    async def monthly(self, user: User, months: int) -> list[UsagePoint]:
        today = self._today()
        periods = [_month_start(today, back) for back in range(months - 1, -1, -1)]
        points = await self._usage.monthly(user.id, since=periods[0])
        return _fill(points, periods)

    async def sessions(self, user: User, limit: int) -> list[SessionUsage]:
        return await self._usage.by_session(user.id, limit=limit)

    @staticmethod
    def _pick(user_limit: int | None, default: int) -> int:
        return default if user_limit is None else user_limit
