import json

from fastapi import APIRouter
from pydantic import BaseModel
from fastapi.responses import StreamingResponse
from chatbot.core.dependencies import get_chat_service
from chatbot.services import document_index_service
from chatbot.services.chat_service import ChatService

router = APIRouter()

chat_service = get_chat_service()


class ChatRequest(BaseModel):
    question: str
    user_id: str


class ChatResponse(BaseModel):
    answer: str


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):

    answer = chat_service.chat(request.question, request.user_id)

    return ChatResponse(answer=answer)


@router.post("/chat/stream")
async def stream_chat(request: ChatRequest):

    async def event_generator():

        try:
            async for token in chat_service.stream_chat(
                request.question, request.user_id
            ):

                event_data = json.dumps({"type": "token", "content": token})

                yield f"data: {event_data}\n\n"

            yield "data: [DONE]\n\n"

        except Exception as e:
            error_data = json.dumps({"type": "error", "message": str(e)})

            yield f"data: {error_data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

@router.post("/chat-marketing", response_model=ChatResponse)
def chat(request: ChatRequest):

    answer = chat_service.chat_marketing(request.question, request.user_id)

    return ChatResponse(answer=answer)