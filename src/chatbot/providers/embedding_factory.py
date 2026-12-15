"""Factory for the embedding model, selected via ``EMBEDDING_PROVIDER``."""

from langchain_core.embeddings import Embeddings

from chatbot.core.config import Settings
from chatbot.core.exceptions import ConfigurationError


def create_embeddings(settings: Settings) -> Embeddings:
    provider = settings.embedding_provider

    if provider == "ollama":
        from langchain_ollama import OllamaEmbeddings

        if not settings.embedding_model:
            raise ConfigurationError("EMBEDDING_MODEL is required for EMBEDDING_PROVIDER=ollama")
        return OllamaEmbeddings(
            model=settings.embedding_model,
            base_url=settings.ollama_base_url,
        )

    if provider == "aws":
        from langchain_aws import BedrockEmbeddings

        if not settings.aws_embedding_model_id:
            raise ConfigurationError(
                "AWS_EMBEDDING_MODEL_ID is required for EMBEDDING_PROVIDER=aws"
            )
        return BedrockEmbeddings(
            model_id=settings.aws_embedding_model_id,
            region_name=settings.aws_region,
        )

    if provider == "azure":
        from langchain_openai import AzureOpenAIEmbeddings

        if not (settings.azure_openai_endpoint and settings.azure_embedding_deployment):
            raise ConfigurationError(
                "AZURE_OPENAI_ENDPOINT and AZURE_EMBEDDING_DEPLOYMENT are required "
                "for EMBEDDING_PROVIDER=azure"
            )
        return AzureOpenAIEmbeddings(
            azure_endpoint=settings.azure_openai_endpoint,
            azure_deployment=settings.azure_embedding_deployment,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
        )

    raise ConfigurationError(f"Unsupported embedding provider: {provider}")
