"""Result and event types shared by the chat services."""

from dataclasses import dataclass, field
from uuid import UUID

from chatbot.domain import TokenUsage


@dataclass(frozen=True)
class ChatResult:
    """Outcome of answering one question (before it is persisted)."""

    answer: str
    usage: TokenUsage
    sources: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class TokenChunk:
    text: str


@dataclass(frozen=True)
class Completed:
    result: ChatResult


# Events emitted by RagChatService.stream / SQLChatService.stream
StreamEvent = TokenChunk | Completed


@dataclass(frozen=True)
class SessionReady:
    session_id: UUID
    title: str


@dataclass(frozen=True)
class ChatReply:
    """A saved assistant reply."""

    session_id: UUID
    message_id: UUID
    answer: str
    usage: TokenUsage
    sources: list[str]


# Events emitted by ConversationService.stream
ConversationEvent = SessionReady | TokenChunk | ChatReply
