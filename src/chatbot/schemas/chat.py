from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from chatbot.domain import ChatMode, MessageRole


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    session_id: UUID | None = Field(
        default=None, description="Continue this session; omit to start a new one."
    )
    mode: ChatMode = Field(
        default="rag",
        description="'rag' answers from documents, 'sql' from the database. "
        "Ignored when continuing an existing session.",
    )


class TokenUsageOut(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    model: str = ""
    estimated: bool = False


class ChatResponse(BaseModel):
    session_id: UUID
    message_id: UUID
    answer: str
    sources: list[str] = []
    usage: TokenUsageOut


class SessionCreate(BaseModel):
    mode: ChatMode = "rag"


class SessionRename(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    mode: ChatMode
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: MessageRole
    content: str
    sources: list[str]
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    created_at: datetime
