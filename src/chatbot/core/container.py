"""Composition root: builds and owns the application's long-lived objects."""

import asyncio
import logging
from dataclasses import dataclass

import asyncpg
from qdrant_client import QdrantClient

from chatbot.core.config import Settings
from chatbot.core.exceptions import ConfigurationError
from chatbot.core.response_cache import ResponseCache
from chatbot.db.migrate import run_migrations
from chatbot.providers.database_factory import create_app_pool, create_database_pool
from chatbot.providers.embedding_factory import create_embeddings
from chatbot.providers.llm_factory import create_llm
from chatbot.repositories.chat import ChatRepository
from chatbot.repositories.usage import UsageRepository
from chatbot.repositories.users import UserRepository
from chatbot.services.auth_service import AuthService
from chatbot.services.conversation_service import ConversationService
from chatbot.services.document_index_service import DocumentIndexService
from chatbot.services.document_paths import DocumentPathResolver
from chatbot.services.rag_chat_service import RagChatService
from chatbot.services.sql_chat_service import SQLChatService
from chatbot.services.usage_service import UsageService

logger = logging.getLogger(__name__)


@dataclass
class Container:
    settings: Settings
    cache: ResponseCache
    index_service: DocumentIndexService
    path_resolver: DocumentPathResolver
    chat_repository: ChatRepository
    auth_service: AuthService
    conversation_service: ConversationService
    usage_service: UsageService
    app_pool: asyncpg.Pool
    business_pool: asyncpg.Pool | None = None

    @classmethod
    async def build(cls, settings: Settings) -> "Container":
        app_db = settings.app_database
        if not (app_db.host and app_db.database):
            raise ConfigurationError(
                "An application database is required: set APP_DB_* or DB_HOST/DB_SCHEMA."
            )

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

        business_pool = None
        sql_service = None
        if settings.sql_chat_enabled:
            business_pool = await create_database_pool(settings)
            sql_service = SQLChatService(
                llm,
                business_pool,
                query_timeout=settings.db_query_timeout_seconds,
                max_rows=settings.db_max_result_rows,
                schema_cache_seconds=settings.db_schema_cache_seconds,
            )
        else:
            logger.warning("Business database not configured; SQL chat mode is disabled")

        app_pool = await create_app_pool(settings)
        await run_migrations(app_pool)

        user_repository = UserRepository(app_pool)
        chat_repository = ChatRepository(app_pool)
        usage_repository = UsageRepository(app_pool)

        return cls(
            settings=settings,
            cache=cache,
            index_service=index_service,
            path_resolver=DocumentPathResolver(settings.documents_root),
            chat_repository=chat_repository,
            auth_service=AuthService(
                user_repository,
                secret_key=settings.jwt_secret_key.get_secret_value(),
                algorithm=settings.jwt_algorithm,
                token_expire_minutes=settings.access_token_expire_minutes,
                allow_registration=settings.allow_registration,
            ),
            conversation_service=ConversationService(
                chat_repository,
                usage_repository,
                rag_service,
                sql_service,
                history_max_messages=settings.history_max_messages,
                history_max_chars=settings.history_max_chars,
                default_daily_limit=settings.default_daily_token_limit,
                default_monthly_limit=settings.default_monthly_token_limit,
            ),
            usage_service=UsageService(
                usage_repository,
                default_daily_limit=settings.default_daily_token_limit,
                default_monthly_limit=settings.default_monthly_token_limit,
            ),
            app_pool=app_pool,
            business_pool=business_pool,
        )

    async def close(self) -> None:
        await self.app_pool.close()
        if self.business_pool is not None:
            await self.business_pool.close()
        await self.cache.close()
