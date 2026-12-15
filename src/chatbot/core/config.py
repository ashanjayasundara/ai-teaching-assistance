from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "LangChain AI Chatbot"
    APP_ENV: str = "local"
    DEBUG: bool = True

    LLM_PROVIDER: str = "ollama"

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"
    EMBEDDING_MODEL: str = ""

    AWS_REGION: str = "us-east-1"
    AWS_BEDROCK_MODEL_ID: str = ""

    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_API_KEY: str = ""
    AZURE_OPENAI_DEPLOYMENT: str = ""
    AZURE_OPENAI_API_VERSION: str = "2024-10-21"

    EMBEDDING_PROVIDER: str = ""
    TEMPERATURE: float = 0.7

    DOCUMENTS_ROOT: str = ""
    CHUNK_SIZE: int = 100
    CHUNK_OVERLAP: int = 100
    MAX_GENERATED_TOKENS: int = 100
    CONTEXT_WINDOW_SIZE: int = 100

    QDRANT_URL: str = ""
    QDRANT_API_KEY: str = ""
    QDRANT_COLLECTION: str = "knowledge-base"

    REDIS_CACHE_HOST: str = ""
    REDIS_CACHE_PORT: int = 6379
    REDIS_CACHE_DB_INDEX: int = 0

    DB_USERNAME: str = ""
    DB_PASSWORD: str = ""
    DB_HOST: str = ""
    DB_SCHEMA: str = ""
    DB_DIALECT: str = ""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )


settings = Settings()
