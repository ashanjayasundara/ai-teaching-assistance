from functools import lru_cache

from chatbot.core.response_cache import ResponseCache
from chatbot.providers.database_factory import create_database
from chatbot.services.document_index_service import DocumentIndexService
from chatbot.services.chat_service import ChatService
from langchain_community.utilities.sql_database import SQLDatabase


@lru_cache(maxsize=1)
def get_document_index_service() -> DocumentIndexService:
    return DocumentIndexService()


@lru_cache
def get_chat_service() -> ChatService:
    return ChatService(document_index_service=get_document_index_service(), cache= get_cache_service())


@lru_cache
def get_cache_service() -> ResponseCache :
    return ResponseCache()         

@lru_cache
def get_database_service() -> SQLDatabase:
    return create_database()
