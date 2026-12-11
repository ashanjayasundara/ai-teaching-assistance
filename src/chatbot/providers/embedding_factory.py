from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings
from langchain_aws import BedrockEmbeddings
from langchain_openai import AzureOpenAIEmbeddings

from chatbot.core.config import settings



def create_embeddings()-> Embeddings:
    provider = settings.EMBEDDING_PROVIDER.lower()

    if provider == "ollama":

        return OllamaEmbeddings(
            model=settings.EMBEDDING_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
        )

    elif provider == "aws":

        return BedrockEmbeddings(
            model_id=settings.AWS_EMBEDDING_MODEL_ID,
            region_name=settings.AWS_REGION,
        )

    elif provider == "azure":

        return AzureOpenAIEmbeddings(
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            azure_deployment=settings.AZURE_EMBEDDING_DEPLOYMENT,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
        )

    else:
        raise ValueError(
            f"Unsupported embedding provider: {provider}"
        )