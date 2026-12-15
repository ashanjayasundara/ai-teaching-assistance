"""Retrieval-augmented question answering over the indexed documents."""

import logging
from collections.abc import AsyncIterator

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.vectorstores import VectorStore

from chatbot.core.response_cache import ResponseCache
from chatbot.services.prompts import RAG_PROMPT

logger = logging.getLogger(__name__)


class RagChatService:
    def __init__(
        self,
        llm: BaseChatModel,
        vector_store: VectorStore,
        cache: ResponseCache,
        *,
        collection: str,
        retrieval_k: int = 4,
        cache_ttl: int | None = None,
    ) -> None:
        self._vector_store = vector_store
        self._cache = cache
        self._collection = collection
        self._retrieval_k = retrieval_k
        self._cache_ttl = cache_ttl
        self._chain = RAG_PROMPT | llm | StrOutputParser()

    async def answer(self, question: str, user_id: str) -> str:
        """Return the full answer, using the cache when possible."""
        cache_key = self._cache_key(question, user_id)

        cached = await self._cache.get(cache_key)
        if cached is not None:
            logger.debug("Response cache hit")
            return cached

        context = await self._retrieve_context(question)
        answer = await self._chain.ainvoke({"context": context, "question": question})

        await self._cache.set(cache_key, answer, ttl=self._cache_ttl)
        return answer

    async def stream(self, question: str, user_id: str) -> AsyncIterator[str]:
        """Yield the answer token by token (a cache hit yields a single chunk)."""
        cache_key = self._cache_key(question, user_id)

        cached = await self._cache.get(cache_key)
        if cached is not None:
            logger.debug("Response cache hit")
            yield cached
            return

        context = await self._retrieve_context(question)
        parts: list[str] = []

        async for token in self._chain.astream({"context": context, "question": question}):
            if token:
                parts.append(token)
                yield token

        if parts:
            await self._cache.set(cache_key, "".join(parts), ttl=self._cache_ttl)

    async def _retrieve_context(self, question: str) -> str:
        documents = await self._vector_store.asimilarity_search(question, k=self._retrieval_k)
        return "\n\n".join(document.page_content for document in documents)

    def _cache_key(self, question: str, user_id: str) -> str:
        return self._cache.generate_key(question, user_id, self._collection)
