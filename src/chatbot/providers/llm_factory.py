from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama
from langchain_aws import ChatBedrockConverse
from langchain_openai import AzureChatOpenAI

from chatbot.core.config import settings


def create_llm() -> BaseChatModel:

    provider = settings.LLM_PROVIDER.lower()

    if provider == "ollama":
        return ChatOllama(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=settings.TEMPERATURE,
            num_predict=settings.MAX_GENERATED_TOKENS,
            num_ctx=settings.CONTEXT_WINDOW_SIZE,
            keep_alive="10m",
        )

    elif provider == "aws":
        return ChatBedrockConverse(
            model=settings.AWS_BEDROCK_MODEL_ID,
            region_name=settings.AWS_REGION,
            temperature=settings.TEMPERATURE,
        )

    elif provider == "azure":
        return AzureChatOpenAI(
            azure_deployment=settings.AZURE_OPENAI_DEPLOYMENT,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            temperature=settings.TEMPERATURE,
        )

    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")