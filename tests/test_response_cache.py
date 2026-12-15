import pytest
from redis.exceptions import RedisError

from chatbot.core.response_cache import ResponseCache


def test_key_is_normalised_and_scoped() -> None:
    a = ResponseCache.generate_key("What  IS this?", "u1", "kb")
    b = ResponseCache.generate_key("what is this?", "u1", "kb")

    assert a == b
    assert a != ResponseCache.generate_key("what is this?", "u2", "kb")
    assert a != ResponseCache.generate_key("what is this?", "u1", "other")
    assert a.startswith("rag:response:")


class _FailingRedis:
    async def get(self, key):
        raise RedisError("down")

    async def set(self, key, value, ex=None):
        raise RedisError("down")


@pytest.mark.anyio
async def test_cache_errors_are_swallowed() -> None:
    cache = ResponseCache(_FailingRedis())  # type: ignore[arg-type]

    assert await cache.get("k") is None
    await cache.set("k", "v")  # must not raise
