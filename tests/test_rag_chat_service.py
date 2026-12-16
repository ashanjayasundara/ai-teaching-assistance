import json

import pytest
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage

from chatbot.services.chat_types import Completed, TokenChunk
from chatbot.services.rag_chat_service import RagChatService
from fakes import UsageChatModel

HISTORY = [HumanMessage("What is X?"), AIMessage("X is a thing.")]


class FakeVectorStore:
    def __init__(self) -> None:
        self.queries: list[str] = []

    async def asimilarity_search(self, query: str, k: int = 4) -> list[Document]:
        self.queries.append(query)
        return [
            Document(page_content="chunk one", metadata={"file_name": "a.md"}),
            Document(page_content="chunk two", metadata={"source": "/docs/b.txt"}),
            Document(page_content="chunk three", metadata={"file_name": "a.md"}),
        ]


@pytest.fixture
def store() -> FakeVectorStore:
    return FakeVectorStore()


def _service(cache, store, llm=None) -> RagChatService:
    return RagChatService(
        llm or FakeListChatModel(responses=["the answer"]),
        store,  # type: ignore[arg-type]
        cache,
        collection="kb",
        retrieval_k=2,
    )


@pytest.mark.anyio
async def test_answer_returns_sources_and_estimated_usage(cache, store) -> None:
    result = await _service(cache, store).answer("What is X?", [], user_id="u1")

    assert result.answer == "the answer"
    assert result.sources == ["a.md", "b.txt"]  # de-duplicated, file names only
    assert result.usage.estimated is True
    assert result.usage.total_tokens > 0


@pytest.mark.anyio
async def test_answer_reports_model_usage(cache, store) -> None:
    llm = UsageChatModel(responses=["the answer"], input_tokens=100, output_tokens=20)

    result = await _service(cache, store, llm).answer("What is X?", [], user_id="u1")

    assert (result.usage.prompt_tokens, result.usage.completion_tokens) == (100, 20)
    assert result.usage.estimated is False


@pytest.mark.anyio
async def test_first_question_is_cached_and_costs_no_tokens_on_hit(cache, store) -> None:
    service = _service(cache, store)

    first = await service.answer("What is X?", [], user_id="u1")
    second = await service.answer("what is   x?", [], user_id="u1")

    assert second.answer == first.answer
    assert second.sources == first.sources
    assert second.usage.total_tokens == 0
    assert len(store.queries) == 1
    assert json.loads(next(iter(cache.store.values())))["answer"] == "the answer"


@pytest.mark.anyio
async def test_follow_up_rewrites_question_and_bypasses_cache(cache, store) -> None:
    # 1st response answers the condense step, 2nd is the final answer.
    llm = FakeListChatModel(responses=["What is the price of X?", "It costs 5."])
    service = _service(cache, store, llm)

    result = await service.answer("and its price?", HISTORY, user_id="u1")

    assert store.queries == ["What is the price of X?"]  # retrieval used the standalone question
    assert result.answer == "It costs 5."
    assert cache.store == {}  # conversation-dependent answers are never cached


@pytest.mark.anyio
async def test_stream_yields_tokens_then_completed(cache, store) -> None:
    events = [e async for e in _service(cache, store).stream("What is X?", [], user_id="u1")]

    assert "".join(e.text for e in events if isinstance(e, TokenChunk)) == "the answer"
    assert isinstance(events[-1], Completed)
    assert events[-1].result.answer == "the answer"
    assert events[-1].result.sources == ["a.md", "b.txt"]


@pytest.mark.anyio
async def test_stream_cache_hit_yields_single_chunk(cache, store) -> None:
    service = _service(cache, store)
    await service.answer("What is X?", [], user_id="u1")
    store.queries.clear()

    events = [e async for e in service.stream("What is X?", [], user_id="u1")]

    assert [e.text for e in events if isinstance(e, TokenChunk)] == ["the answer"]
    assert store.queries == []
