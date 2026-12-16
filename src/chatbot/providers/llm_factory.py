"""Factory for the chat model, selected via ``LLM_PROVIDER``."""

from langchain_core.language_models import BaseChatModel

from chatbot.core.config import Settings
from chatbot.core.exceptions import ConfigurationError


def create_llm(settings: Settings) -> BaseChatModel:
    provider = settings.llm_provider

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=settings.temperature,
            num_predict=settings.max_generated_tokens,
            num_ctx=settings.context_window_size,
            reasoning=settings.ollama_reasoning,
            keep_alive="10m",
        )

    if provider == "aws":
        from langchain_aws import ChatBedrockConverse

        if not settings.aws_bedrock_model_id:
            raise ConfigurationError("AWS_BEDROCK_MODEL_ID is required for LLM_PROVIDER=aws")
        return ChatBedrockConverse(
            model=settings.aws_bedrock_model_id,
            region_name=settings.aws_region,
            temperature=settings.temperature,
            max_tokens=settings.max_generated_tokens,
        )

    if provider == "azure":
        from langchain_openai import AzureChatOpenAI

        if not (settings.azure_openai_endpoint and settings.azure_openai_deployment):
            raise ConfigurationError(
                "AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_DEPLOYMENT are required "
                "for LLM_PROVIDER=azure"
            )
        return AzureChatOpenAI(
            azure_deployment=settings.azure_openai_deployment,
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
            temperature=settings.temperature,
            max_tokens=settings.max_generated_tokens,
        )

    raise ConfigurationError(f"Unsupported LLM provider: {provider}")
