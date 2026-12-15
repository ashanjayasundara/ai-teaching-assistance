"""Factory for the asyncpg connection pool used by SQL chat."""

import asyncpg

from chatbot.core.config import Settings


async def create_database_pool(settings: Settings) -> asyncpg.Pool:
    return await asyncpg.create_pool(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_username,
        password=settings.db_password.get_secret_value(),
        database=settings.db_name,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
    )
