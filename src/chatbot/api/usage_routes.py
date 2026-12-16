"""Token usage endpoints (current user only)."""

from typing import Annotated

from fastapi import APIRouter, Query

from chatbot.api.dependencies import CurrentUser, UsageServiceDep
from chatbot.schemas.usage import SessionUsageOut, UsagePointOut, UsageSummary

router = APIRouter(prefix="/usage", tags=["Token usage"])


@router.get("/summary", response_model=UsageSummary)
async def summary(user: CurrentUser, service: UsageServiceDep) -> UsageSummary:
    totals, daily_limit, monthly_limit = await service.summary(user)
    return UsageSummary(
        today=totals.today,
        this_month=totals.this_month,
        all_time=totals.all_time,
        daily_limit=daily_limit,
        monthly_limit=monthly_limit,
    )


@router.get("/daily", response_model=list[UsagePointOut])
async def daily(
    user: CurrentUser,
    service: UsageServiceDep,
    days: Annotated[int, Query(ge=1, le=366)] = 30,
) -> list[UsagePointOut]:
    return [UsagePointOut.model_validate(p) for p in await service.daily(user, days)]


@router.get("/monthly", response_model=list[UsagePointOut])
async def monthly(
    user: CurrentUser,
    service: UsageServiceDep,
    months: Annotated[int, Query(ge=1, le=36)] = 12,
) -> list[UsagePointOut]:
    return [UsagePointOut.model_validate(p) for p in await service.monthly(user, months)]


@router.get("/sessions", response_model=list[SessionUsageOut])
async def sessions(
    user: CurrentUser,
    service: UsageServiceDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[SessionUsageOut]:
    return [SessionUsageOut.model_validate(s) for s in await service.sessions(user, limit)]
