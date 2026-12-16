import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from chatbot.services.token_tracking import estimate_tokens, new_usage_handler, usage_from_handler
from fakes import UsageChatModel


def test_estimate_tokens() -> None:
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcde") == 2


@pytest.mark.anyio
async def test_reported_usage_is_summed_across_calls() -> None:
    llm = UsageChatModel(responses=["a"], input_tokens=10, output_tokens=5)
    chain = ChatPromptTemplate.from_template("{q}") | llm | StrOutputParser()
    handler = new_usage_handler()

    await chain.ainvoke({"q": "hi"}, config={"callbacks": [handler]})
    await chain.ainvoke({"q": "again"}, config={"callbacks": [handler]})
    usage = usage_from_handler(handler, prompt_text="", completion_text="")

    assert (usage.prompt_tokens, usage.completion_tokens, usage.total_tokens) == (20, 10, 30)
    assert usage.model == "fake-model"
    assert usage.estimated is False


@pytest.mark.anyio
async def test_usage_is_estimated_when_model_reports_none() -> None:
    chain = ChatPromptTemplate.from_template("{q}") | FakeListChatModel(responses=["ok"])
    handler = new_usage_handler()

    await chain.ainvoke({"q": "hi"}, config={"callbacks": [handler]})
    usage = usage_from_handler(handler, prompt_text="x" * 40, completion_text="y" * 8)

    assert usage.estimated is True
    assert (usage.prompt_tokens, usage.completion_tokens) == (10, 2)
