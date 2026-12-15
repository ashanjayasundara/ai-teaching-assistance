"""FastAPI dependencies exposing the services owned by the app container."""

from typing import Annotated

from fastapi import Depends, Request

from chatbot.core.container import Container
from chatbot.core.exceptions import FeatureUnavailableError
from chatbot.services.document_index_service import DocumentIndexService
from chatbot.services.document_paths import DocumentPathResolver
from chatbot.services.rag_chat_service import RagChatService
from chatbot.services.sql_chat_service import SQLChatService


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def get_rag_service(container: ContainerDep) -> RagChatService:
    return container.rag_service


def get_sql_service(container: ContainerDep) -> SQLChatService:
    if container.sql_service is None:
        raise FeatureUnavailableError("SQL chat is not configured on this server.")
    return container.sql_service


def get_index_service(container: ContainerDep) -> DocumentIndexService:
    return container.index_service


def get_path_resolver(container: ContainerDep) -> DocumentPathResolver:
    return container.path_resolver


RagServiceDep = Annotated[RagChatService, Depends(get_rag_service)]
SQLServiceDep = Annotated[SQLChatService, Depends(get_sql_service)]
IndexServiceDep = Annotated[DocumentIndexService, Depends(get_index_service)]
PathResolverDep = Annotated[DocumentPathResolver, Depends(get_path_resolver)]
