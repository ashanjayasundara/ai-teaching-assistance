"""Chat session (history) endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from chatbot.api.dependencies import ChatRepositoryDep, CurrentUser
from chatbot.core.exceptions import ResourceNotFoundError
from chatbot.schemas.chat import MessageOut, SessionCreate, SessionOut, SessionRename

router = APIRouter(prefix="/sessions", tags=["Chat sessions"])


@router.get("", response_model=list[SessionOut])
async def list_sessions(
    user: CurrentUser,
    chats: ChatRepositoryDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[SessionOut]:
    sessions = await chats.list_sessions(user.id, limit=limit, offset=offset)
    return [SessionOut.model_validate(s) for s in sessions]


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
async def create_session(
    request: SessionCreate, user: CurrentUser, chats: ChatRepositoryDep
) -> SessionOut:
    return SessionOut.model_validate(await chats.create_session(user.id, request.mode))


@router.get("/{session_id}/messages", response_model=list[MessageOut])
async def list_messages(
    session_id: UUID,
    user: CurrentUser,
    chats: ChatRepositoryDep,
    limit: Annotated[int | None, Query(ge=1, le=500)] = None,
) -> list[MessageOut]:
    if await chats.get_session(session_id, user.id) is None:
        raise ResourceNotFoundError("Chat session not found.")
    messages = await chats.list_messages(session_id, limit=limit)
    return [MessageOut.model_validate(m) for m in messages]


@router.patch("/{session_id}", response_model=SessionOut)
async def rename_session(
    session_id: UUID, request: SessionRename, user: CurrentUser, chats: ChatRepositoryDep
) -> SessionOut:
    session = await chats.rename_session(session_id, user.id, request.title.strip())
    if session is None:
        raise ResourceNotFoundError("Chat session not found.")
    return SessionOut.model_validate(session)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: UUID, user: CurrentUser, chats: ChatRepositoryDep) -> None:
    if not await chats.delete_session(session_id, user.id):
        raise ResourceNotFoundError("Chat session not found.")
