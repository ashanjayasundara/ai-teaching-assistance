import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from chatbot.domain import TokenUsage
from chatbot.services.usage_service import UsageService, _month_start
from fakes import FakeUsageRepository, days_ago


def _record(user_id, days: int, prompt: int, completion: int) -> dict:
    return {
        "user_id": user_id,
        "session_id": uuid.uuid4(),
        "usage": TokenUsage(prompt_tokens=prompt, completion_tokens=completion),
        "date": days_ago(days),
    }


def _user(user_id, **limits):
    return SimpleNamespace(
        id=user_id,
        daily_token_limit=limits.get("daily"),
        monthly_token_limit=limits.get("monthly"),
    )


@pytest.mark.anyio
async def test_daily_series_is_zero_filled_and_ordered() -> None:
    user_id = uuid.uuid4()
    repo = FakeUsageRepository([_record(user_id, 0, 10, 5), _record(user_id, 2, 4, 1)])
    service = UsageService(repo)  # type: ignore[arg-type]

    points = await service.daily(_user(user_id), days=4)  # type: ignore[arg-type]

    assert [p.period for p in points] == [days_ago(3), days_ago(2), days_ago(1), days_ago(0)]
    assert [p.total_tokens for p in points] == [0, 5, 0, 15]
    assert points[-1].requests == 1


@pytest.mark.anyio
async def test_monthly_series_covers_requested_months() -> None:
    user_id = uuid.uuid4()
    repo = FakeUsageRepository([_record(user_id, 0, 10, 5)])
    service = UsageService(repo)  # type: ignore[arg-type]

    points = await service.monthly(_user(user_id), months=3)  # type: ignore[arg-type]

    assert len(points) == 3
    assert all(p.period.day == 1 for p in points)
    assert points[-1].period == datetime.now(UTC).date().replace(day=1)
    assert [p.total_tokens for p in points] == [0, 0, 15]


@pytest.mark.anyio
async def test_summary_uses_user_limit_over_default() -> None:
    user_id = uuid.uuid4()
    repo = FakeUsageRepository([_record(user_id, 0, 10, 5)])
    service = UsageService(repo, default_daily_limit=100, default_monthly_limit=1000)  # type: ignore[arg-type]

    totals, daily, monthly = await service.summary(_user(user_id, daily=50))  # type: ignore[arg-type]

    assert totals.today == totals.this_month == totals.all_time == 15
    assert (daily, monthly) == (50, 1000)


def test_month_start_wraps_across_years() -> None:
    from datetime import date

    assert _month_start(date(2026, 2, 15), 0) == date(2026, 2, 1)
    assert _month_start(date(2026, 2, 15), 2) == date(2025, 12, 1)
    assert _month_start(date(2026, 1, 31), 12) == date(2025, 1, 1)
