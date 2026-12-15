"""Application settings, loaded from environment variables / ``.env``."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = Literal["ollama", "aws", "azure"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    # --- Application -------------------------------------------------------
    app_name: str = "LangChain AI Chatbot"
    app_env: str = "local"
    debug: bool = False
    log_level: str = "INFO"

    # --- LLM ---------------------------------------------------------------
    llm_provider: Provider = "ollama"
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_generated_tokens: int = Field(default=1024, gt=0)
    context_window_size: int = Field(default=4096, gt=0)

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    aws_region: str = "us-east-1"
    aws_bedrock_model_id: str = ""

    azure_openai_endpoint: str = ""
    azure_openai_api_key: SecretStr = SecretStr("")
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-10-21"

    # --- Embeddings --------------------------------------------------------
    embedding_provider: Provider = "ollama"
    embedding_model: str = ""
    aws_embedding_model_id: str = ""
    azure_embedding_deployment: str = ""

    # --- Document indexing / retrieval ------------------------------------
    documents_root: Path = Path("docs")
    chunk_size: int = Field(default=1000, gt=0)
    chunk_overlap: int = Field(default=200, ge=0)
    retrieval_k: int = Field(default=4, gt=0)

    # --- Qdrant ------------------------------------------------------------
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr = SecretStr("")
    qdrant_collection: str = "knowledge-base"

    # --- Redis response cache ---------------------------------------------
    redis_cache_host: str = "localhost"
    redis_cache_port: int = 6379
    redis_cache_db_index: int = Field(default=0, ge=0)
    cache_ttl_seconds: int = Field(default=3600, gt=0)

    # --- SQL database (natural-language-to-SQL chat) -----------------------
    db_dialect: Literal["postgresql"] = "postgresql"
    db_host: str = ""
    db_port: int = 5432
    db_username: str = ""
    db_password: SecretStr = SecretStr("")
    db_name: str = Field(
        default="",
        validation_alias=AliasChoices("db_name", "db_schema"),
    )
    db_pool_min_size: int = Field(default=1, ge=0)
    db_pool_max_size: int = Field(default=10, ge=1)
    db_query_timeout_seconds: float = Field(default=15.0, gt=0)
    db_max_result_rows: int = Field(default=200, gt=0)
    db_schema_cache_seconds: int = Field(default=300, ge=0)

    @field_validator("llm_provider", "embedding_provider", "db_dialect", mode="before")
    @classmethod
    def _normalise_choice(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _validate_chunking(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        return self

    @property
    def sql_chat_enabled(self) -> bool:
        """The SQL chat feature is only available when a database is configured."""
        return bool(self.db_host and self.db_name)


@lru_cache
def get_settings() -> Settings:
    return Settings()
