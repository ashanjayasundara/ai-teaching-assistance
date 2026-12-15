"""Chat endpoints."""

import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from chatbot.api.dependencies import RagServiceDep, SQLServiceDep
from chatbot.schemas.chat import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, service: RagServiceDep) -> ChatResponse:
    answer = await service.answer(request.question, request.user_id)
    return ChatResponse(answer=answer)


@router.post("/chat/stream")
async def stream_chat(request: ChatRequest, service: RagServiceDep) -> StreamingResponse:
    """Server-sent events: ``token`` events, then ``[DONE]`` (or an ``error`` event)."""

    async def event_stream() -> AsyncIterator[str]:
        try:
            async for token in service.stream(request.question, request.user_id):
                yield _sse({"type": "token", "content": token})
            yield "data: [DONE]\n\n"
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


@router.post("/chat-marketing", response_model=ChatResponse)
async def chat_marketing(request: ChatRequest, service: SQLServiceDep) -> ChatResponse:
    answer = await service.answer(request.question, request.user_id)
    return ChatResponse(answer=answer)


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"
