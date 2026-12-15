import pytest


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class InMemoryCache:
    """Drop-in stand-in for ``ResponseCache``."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    @staticmethod
    def generate_key(question: str, user_id: str, collection: str) -> str:
        from chatbot.core.response_cache import ResponseCache

        return ResponseCache.generate_key(question, user_id, collection)

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: str, ttl: int | None = None) -> None:
        self.store[key] = value

    async def close(self) -> None:
        pass


@pytest.fixture
def cache() -> InMemoryCache:
    return InMemoryCache()
