"""Factories for the asyncpg connection pools."""

import json

import asyncpg

from chatbot.core.config import DatabaseConfig, Settings


async def _init_connection(conn: asyncpg.Connection) -> None:
    # Return jsonb columns as Python objects instead of raw strings.
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")


async def _create_pool(config: DatabaseConfig, *, min_size: int, max_size: int) -> asyncpg.Pool:
    return await asyncpg.create_pool(
        host=config.host,
        port=config.port,
        user=config.user,
        password=config.password,
        database=config.database,
        min_size=min_size,
        max_size=max_size,
        init=_init_connection,
    )


async def create_database_pool(settings: Settings) -> asyncpg.Pool:
    """Pool for the (read-only) business database used by SQL chat."""
    config = DatabaseConfig(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_username,
        password=settings.db_password.get_secret_value(),
        database=settings.db_name,
    )
    return await _create_pool(
        config, min_size=settings.db_pool_min_size, max_size=settings.db_pool_max_size
    )


async def create_app_pool(settings: Settings) -> asyncpg.Pool:
    """Pool for the application database (users, chat history, token usage)."""
    return await _create_pool(
        settings.app_database,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
    )
