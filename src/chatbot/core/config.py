from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_NAME: str = "LangChain AI Chatbot"
    APP_ENV: str = "local"
    DEBUG: bool = True

    LLM_PROVIDER: str = "ollama"

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"
    EMBEDDING_MODEL:str = ""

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

    QDRANT_URL: str = ""
    QDRANT_API_KEY:str = ""
    QDRANT_COLLECTION:str ="knowledge-base"


    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

settings = Settings()
