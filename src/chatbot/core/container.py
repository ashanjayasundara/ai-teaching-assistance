"""Composition root: builds and owns the application's long-lived objects."""

import asyncio
import logging
from dataclasses import dataclass

import asyncpg
from qdrant_client import QdrantClient

from chatbot.core.config import Settings
from chatbot.core.response_cache import ResponseCache
from chatbot.providers.database_factory import create_database_pool
from chatbot.providers.embedding_factory import create_embeddings
from chatbot.providers.llm_factory import create_llm
from chatbot.services.document_index_service import DocumentIndexService
from chatbot.services.document_paths import DocumentPathResolver
from chatbot.services.rag_chat_service import RagChatService
from chatbot.services.sql_chat_service import SQLChatService

logger = logging.getLogger(__name__)


@dataclass
class Container:
    settings: Settings
    cache: ResponseCache
    index_service: DocumentIndexService
    path_resolver: DocumentPathResolver
    rag_service: RagChatService
    sql_service: SQLChatService | None = None
    db_pool: asyncpg.Pool | None = None

    @classmethod
    async def build(cls, settings: Settings) -> "Container":
        llm = create_llm(settings)
        embeddings = create_embeddings(settings)
        cache = ResponseCache.from_settings(settings)

        qdrant = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key.get_secret_value() or None,
        )
        # Talks to Qdrant / the embedding model, so keep it off the event loop.
        index_service = await asyncio.to_thread(
            DocumentIndexService,
            client=qdrant,
            embeddings=embeddings,
            collection_name=settings.qdrant_collection,
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )

        rag_service = RagChatService(
            llm,
            index_service.vector_store,
            cache,
            collection=settings.qdrant_collection,
            retrieval_k=settings.retrieval_k,
            cache_ttl=settings.cache_ttl_seconds,
        )

        db_pool = None
        sql_service = None
        if settings.sql_chat_enabled:
            db_pool = await create_database_pool(settings)
            sql_service = SQLChatService(
                llm,
                db_pool,
                query_timeout=settings.db_query_timeout_seconds,
                max_rows=settings.db_max_result_rows,
                schema_cache_seconds=settings.db_schema_cache_seconds,
            )
        else:
            logger.warning("Database not configured; SQL chat endpoint is disabled")

        return cls(
            settings=settings,
            cache=cache,
            index_service=index_service,
            path_resolver=DocumentPathResolver(settings.documents_root),
            rag_service=rag_service,
            sql_service=sql_service,
            db_pool=db_pool,
        )

    async def close(self) -> None:
        if self.db_pool is not None:
            await self.db_pool.close()
        await self.cache.close()
