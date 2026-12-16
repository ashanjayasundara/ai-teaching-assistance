"""Persistent domain records (rows of the application database)."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

ChatMode = Literal["rag", "sql"]
MessageRole = Literal["user", "assistant"]


class User(BaseModel):
    id: UUID
    username: str
    email: str
    full_name: str
    password_hash: str
    is_active: bool
    is_admin: bool
    daily_token_limit: int | None
    monthly_token_limit: int | None
    created_at: datetime
    last_login_at: datetime | None


class ChatSession(BaseModel):
    id: UUID
    user_id: UUID
    title: str
    mode: ChatMode
    created_at: datetime
    updated_at: datetime


class ChatMessage(BaseModel):
    id: UUID
    session_id: UUID
    role: MessageRole
    content: str
    sources: list[str]
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    created_at: datetime


@dataclass(frozen=True)
class TokenUsage:
    """Tokens consumed by one answered question (possibly several LLM calls)."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = ""
    estimated: bool = False

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class UsageTotals(BaseModel):
    today: int
    this_month: int
    all_time: int


class UsagePoint(BaseModel):
    """Aggregated usage for one day or one month."""

    period: date
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    requests: int


class SessionUsage(BaseModel):
    session_id: UUID
    title: str
    mode: ChatMode
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    requests: int
    last_used_at: datetime
