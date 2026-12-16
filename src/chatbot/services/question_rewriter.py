"""Rewrite follow-up questions into standalone ones using the chat history."""

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableConfig

from chatbot.services.prompts import CONDENSE_PROMPT


class QuestionRewriter:
    def __init__(self, llm: BaseChatModel) -> None:
        self._chain = CONDENSE_PROMPT | llm | StrOutputParser()

    async def rewrite(
        self,
        question: str,
        history: list[BaseMessage],
        config: RunnableConfig | None = None,
    ) -> str:
        """Return a self-contained version of ``question`` (unchanged without history)."""
        if not history:
            return question

        rewritten = await self._chain.ainvoke(
            {"question": question, "history": history}, config=config
        )
        return rewritten.strip() or question
