"""Chat endpoints."""

import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from chatbot.api.dependencies import ConversationServiceDep, CurrentUser
from chatbot.core.exceptions import ChatbotError
from chatbot.schemas.chat import ChatRequest, ChatResponse, TokenUsageOut
from chatbot.services.chat_types import ChatReply, SessionReady, TokenChunk

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Chat"])


def _usage_out(reply: ChatReply) -> TokenUsageOut:
    usage = reply.usage
    return TokenUsageOut(
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
        model=usage.model,
        estimated=usage.estimated,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest, user: CurrentUser, service: ConversationServiceDep
) -> ChatResponse:
    reply = await service.ask(
        user, question=request.question, session_id=request.session_id, mode=request.mode
    )
    return ChatResponse(
        session_id=reply.session_id,
        message_id=reply.message_id,
        answer=reply.answer,
        sources=reply.sources,
        usage=_usage_out(reply),
    )


@router.post("/chat/stream")
async def stream_chat(
    request: ChatRequest, user: CurrentUser, service: ConversationServiceDep
) -> StreamingResponse:
    """Server-sent events.

    Event ``type`` is one of ``session`` (first), ``token`` (repeated), ``done``
    (final, with usage and sources) or ``error``; the stream ends with ``[DONE]``.
    """

    async def event_stream() -> AsyncIterator[str]:
        try:
            async for event in service.stream(
                user,
                question=request.question,
                session_id=request.session_id,
                mode=request.mode,
            ):
                if isinstance(event, SessionReady):
                    yield _sse(
                        {
                            "type": "session",
                            "session_id": str(event.session_id),
                            "title": event.title,
                        }
                    )
                elif isinstance(event, TokenChunk):
                    yield _sse({"type": "token", "content": event.text})
                else:
                    yield _sse(
                        {
                            "type": "done",
                            "session_id": str(event.session_id),
                            "message_id": str(event.message_id),
                            "answer": event.answer,
                            "sources": event.sources,
                            "usage": _usage_out(event).model_dump(),
                        }
                    )
            yield "data: [DONE]\n\n"
        except ChatbotError as exc:
            # Expected failures (quota, unsafe SQL, ...) carry a user-safe message.
            yield _sse({"type": "error", "message": str(exc)})
        except Exception:
            logger.exception("Streaming chat failed")
            yield _sse({"type": "error", "message": "Failed to generate a response."})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"
