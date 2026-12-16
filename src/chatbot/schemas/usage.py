from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from chatbot.domain import ChatMode


class UsageSummary(BaseModel):
    """Current consumption against the user's limits (0 = unlimited)."""

    today: int
    this_month: int
    all_time: int
    daily_limit: int
    monthly_limit: int


class UsagePointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    period: date
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    requests: int


class SessionUsageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: UUID
    title: str
    mode: ChatMode
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    requests: int
    last_used_at: datetime
