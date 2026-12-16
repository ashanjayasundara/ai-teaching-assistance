"""Redis-backed cache for generated answers.

Cache failures never break a request: they are logged and treated as a miss.
"""

import hashlib
import logging

import redis.asyncio as redis
from redis.exceptions import RedisError

from chatbot.core.config import Settings

logger = logging.getLogger(__name__)

_KEY_PREFIX = "rag:response:v2:"


class ResponseCache:
    def __init__(self, client: redis.Redis, default_ttl: int = 3600) -> None:
        self._client = client
        self._default_ttl = default_ttl

    @classmethod
    def from_settings(cls, settings: Settings) -> "ResponseCache":
        client = redis.Redis(
            host=settings.redis_cache_host,
            port=settings.redis_cache_port,
            db=settings.redis_cache_db_index,
            decode_responses=True,
        )
        return cls(client, default_ttl=settings.cache_ttl_seconds)

    @staticmethod
    def generate_key(question: str, user_id: str, collection: str) -> str:
        normalized_question = " ".join(question.lower().split())
        raw_key = f"{user_id}:{collection}:{normalized_question}"
        return _KEY_PREFIX + hashlib.sha256(raw_key.encode()).hexdigest()

    async def get(self, key: str) -> str | None:
        try:
            return await self._client.get(key)
        except RedisError:
            logger.warning("Cache read failed; treating as miss", exc_info=True)
            return None

    async def set(self, key: str, value: str, ttl: int | None = None) -> None:
        try:
            await self._client.set(key, value, ex=ttl or self._default_ttl)
        except RedisError:
            logger.warning("Cache write failed; continuing without cache", exc_info=True)

    async def close(self) -> None:
        await self._client.aclose()
