"""Collect token usage reported by LangChain chat models."""

import math

from langchain_core.callbacks import UsageMetadataCallbackHandler

from chatbot.domain import TokenUsage


def new_usage_handler() -> UsageMetadataCallbackHandler:
    """A callback handler that sums usage over every LLM call made with it."""
    return UsageMetadataCallbackHandler()


def estimate_tokens(text: str) -> int:
    """Rough estimate (~4 characters per token) used when a model reports no usage."""
    return math.ceil(len(text) / 4) if text else 0


def usage_from_handler(
    handler: UsageMetadataCallbackHandler, *, prompt_text: str, completion_text: str
) -> TokenUsage:
    """Convert the handler's totals to ``TokenUsage``, estimating if nothing was reported."""
    reported = handler.usage_metadata
    prompt = sum(u.get("input_tokens", 0) for u in reported.values())
    completion = sum(u.get("output_tokens", 0) for u in reported.values())

    if prompt or completion:
        return TokenUsage(
            prompt_tokens=prompt,
            completion_tokens=completion,
            model=", ".join(sorted(reported)),
            estimated=False,
        )

    return TokenUsage(
        prompt_tokens=estimate_tokens(prompt_text),
        completion_tokens=estimate_tokens(completion_text),
        model="",
        estimated=True,
    )
