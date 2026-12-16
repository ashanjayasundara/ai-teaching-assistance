"""FastAPI dependencies exposing the services owned by the app container."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from chatbot.core.container import Container
from chatbot.core.exceptions import AuthenticationError, PermissionDeniedError
from chatbot.domain import User
from chatbot.repositories.chat import ChatRepository
from chatbot.services.auth_service import AuthService
from chatbot.services.conversation_service import ConversationService
from chatbot.services.document_index_service import DocumentIndexService
from chatbot.services.document_paths import DocumentPathResolver
from chatbot.services.usage_service import UsageService

# auto_error=False: missing credentials are reported by our own 401 handler.
_bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def get_auth_service(container: ContainerDep) -> AuthService:
    return container.auth_service


def get_conversation_service(container: ContainerDep) -> ConversationService:
    return container.conversation_service


def get_usage_service(container: ContainerDep) -> UsageService:
    return container.usage_service


def get_chat_repository(container: ContainerDep) -> ChatRepository:
    return container.chat_repository


def get_index_service(container: ContainerDep) -> DocumentIndexService:
    return container.index_service


def get_path_resolver(container: ContainerDep) -> DocumentPathResolver:
    return container.path_resolver


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
ConversationServiceDep = Annotated[ConversationService, Depends(get_conversation_service)]
UsageServiceDep = Annotated[UsageService, Depends(get_usage_service)]
ChatRepositoryDep = Annotated[ChatRepository, Depends(get_chat_repository)]
IndexServiceDep = Annotated[DocumentIndexService, Depends(get_index_service)]
PathResolverDep = Annotated[DocumentPathResolver, Depends(get_path_resolver)]


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    auth: AuthServiceDep,
) -> User:
    if credentials is None:
        raise AuthenticationError("Not authenticated.")
    return await auth.authenticate(credentials.credentials)


async def get_admin_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    if not user.is_admin:
        raise PermissionDeniedError("Administrator access required.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(get_admin_user)]
