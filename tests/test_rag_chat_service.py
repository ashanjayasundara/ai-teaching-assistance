import pytest
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from chatbot.services.rag_chat_service import RagChatService


class FakeVectorStore:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []

    async def asimilarity_search(self, query: str, k: int = 4) -> list[Document]:
        self.calls.append((query, k))
        return [Document(page_content="chunk one"), Document(page_content="chunk two")]


@pytest.fixture
def store() -> FakeVectorStore:
    return FakeVectorStore()


def _service(cache, store, responses=("the answer",)) -> RagChatService:
    return RagChatService(
        FakeListChatModel(responses=list(responses)),
        store,  # type: ignore[arg-type]
        cache,
        collection="kb",
        retrieval_k=2,
    )


@pytest.mark.anyio
async def test_answer_retrieves_and_caches(cache, store) -> None:
    service = _service(cache, store)

    assert await service.answer("What is X?", "u1") == "the answer"
    assert store.calls == [("What is X?", 2)]
    assert list(cache.store.values()) == ["the answer"]


@pytest.mark.anyio
async def test_answer_uses_cache(cache, store) -> None:
    service = _service(cache, store, responses=["first", "second"])

    first = await service.answer("What is X?", "u1")
    second = await service.answer("what is   x?", "u1")

    assert first == second == "first"
    assert len(store.calls) == 1


@pytest.mark.anyio
async def test_stream_yields_tokens_and_caches_full_answer(cache, store) -> None:
    service = _service(cache, store)

    tokens = [token async for token in service.stream("What is X?", "u1")]

    assert "".join(tokens) == "the answer"
    assert list(cache.store.values()) == ["the answer"]


@pytest.mark.anyio
async def test_stream_cache_hit_yields_single_chunk(cache, store) -> None:
    service = _service(cache, store)
    await service.answer("What is X?", "u1")
    store.calls.clear()

    tokens = [token async for token in service.stream("What is X?", "u1")]

    assert tokens == ["the answer"]
    assert store.calls == []
