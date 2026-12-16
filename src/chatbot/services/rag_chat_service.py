"""Retrieval-augmented, history-aware question answering over indexed documents."""

import json
import logging
from collections.abc import AsyncIterator
from pathlib import Path

from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.vectorstores import VectorStore

from chatbot.core.response_cache import ResponseCache
from chatbot.domain import TokenUsage
from chatbot.services.chat_types import ChatResult, Completed, StreamEvent, TokenChunk
from chatbot.services.prompts import RAG_PROMPT
from chatbot.services.question_rewriter import QuestionRewriter
from chatbot.services.token_tracking import new_usage_handler, usage_from_handler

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
        self._rewriter = QuestionRewriter(llm)
        self._chain = RAG_PROMPT | llm | StrOutputParser()

    async def answer(
        self, question: str, history: list[BaseMessage], *, user_id: str
    ) -> ChatResult:
        cached = await self._get_cached(question, history, user_id)
        if cached is not None:
            return cached

        handler = new_usage_handler()
        config = {"callbacks": [handler]}
        context, sources = await self._retrieve(question, history, config)

        answer = await self._chain.ainvoke(
            {"context": context, "question": question, "history": history}, config=config
        )

        result = self._result(handler, question, context, history, answer, sources)
        await self._store_cached(question, history, user_id, result)
        return result

    async def stream(
        self, question: str, history: list[BaseMessage], *, user_id: str
    ) -> AsyncIterator[StreamEvent]:
        """Yield ``TokenChunk`` events, then one ``Completed`` event."""
        cached = await self._get_cached(question, history, user_id)
        if cached is not None:
            yield TokenChunk(cached.answer)
            yield Completed(cached)
            return

        handler = new_usage_handler()
        config = {"callbacks": [handler]}
        context, sources = await self._retrieve(question, history, config)

        parts: list[str] = []
        async for token in self._chain.astream(
            {"context": context, "question": question, "history": history}, config=config
        ):
            if token:
                parts.append(token)
                yield TokenChunk(token)

        result = self._result(handler, question, context, history, "".join(parts), sources)
        await self._store_cached(question, history, user_id, result)
        yield Completed(result)

    # ------------------------------------------------------------------ steps
    async def _retrieve(
        self, question: str, history: list[BaseMessage], config: dict
    ) -> tuple[str, list[str]]:
        # Follow-ups ("and its price?") must be made standalone before searching.
        search_query = await self._rewriter.rewrite(question, history, config)
        documents = await self._vector_store.asimilarity_search(search_query, k=self._retrieval_k)
        context = "\n\n".join(document.page_content for document in documents)
        return context, self._sources(documents)

    @staticmethod
    def _sources(documents: list[Document]) -> list[str]:
        names: dict[str, None] = {}  # ordered, de-duplicated
        for document in documents:
            name = (
                document.metadata.get("file_name")
                or Path(str(document.metadata.get("source", ""))).name
            )
            if name:
                names[name] = None
        return list(names)

    @staticmethod
    def _result(
        handler: UsageMetadataCallbackHandler,
        question: str,
        context: str,
        history: list[BaseMessage],
        answer: str,
        sources: list[str],
    ) -> ChatResult:
        history_text = "\n".join(str(message.content) for message in history)
        usage = usage_from_handler(
            handler,
            prompt_text=f"{context}\n{history_text}\n{question}",
            completion_text=answer,
        )
        return ChatResult(answer=answer, usage=usage, sources=sources)

    # ------------------------------------------------------------------ cache
    # Answers depend on the conversation, so only history-free questions are cached.
    async def _get_cached(
        self, question: str, history: list[BaseMessage], user_id: str
    ) -> ChatResult | None:
        if history:
            return None
        raw = await self._cache.get(self._cache_key(question, user_id))
        if raw is None:
            return None
        try:
            payload = json.loads(raw)
            logger.debug("Response cache hit")
            # A cache hit costs no tokens.
            return ChatResult(
                answer=payload["answer"],
                usage=TokenUsage(model="cache"),
                sources=payload.get("sources", []),
            )
        except (ValueError, KeyError, TypeError):
            return None

    async def _store_cached(
        self, question: str, history: list[BaseMessage], user_id: str, result: ChatResult
    ) -> None:
        if history or not result.answer:
            return
        payload = json.dumps({"answer": result.answer, "sources": result.sources})
        await self._cache.set(self._cache_key(question, user_id), payload, ttl=self._cache_ttl)

    def _cache_key(self, question: str, user_id: str) -> str:
        return self._cache.generate_key(question, user_id, self._collection)
