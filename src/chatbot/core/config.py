"""Application settings, loaded from environment variables / ``.env``."""

import logging
import secrets
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

Provider = Literal["ollama", "aws", "azure"]


@dataclass(frozen=True)
class DatabaseConfig:
    host: str
    port: int
    user: str
    password: str
    database: str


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
    # For "thinking" models (qwen3, deepseek-r1, ...): False disables hidden
    # reasoning, which otherwise eats MAX_GENERATED_TOKENS. None = model default.
    ollama_reasoning: bool | None = None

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

    # --- Application database (users, chat history, token usage) ------------
    # Leave APP_DB_HOST empty to reuse the DB_* connection. For production use
    # a separate database/role from the read-only SQL chat connection.
    app_db_host: str = ""
    app_db_port: int = 5432
    app_db_username: str = ""
    app_db_password: SecretStr = SecretStr("")
    app_db_name: str = ""

    # --- Authentication ------------------------------------------------------
    jwt_secret_key: SecretStr = SecretStr("")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=480, gt=0)
    allow_registration: bool = True

    # --- Conversation history & token quotas --------------------------------
    history_max_messages: int = Field(default=10, ge=0)
    history_max_chars: int = Field(default=2000, gt=0)
    # 0 means unlimited. Per-user limits (users table) take precedence.
    default_daily_token_limit: int = Field(default=0, ge=0)
    default_monthly_token_limit: int = Field(default=0, ge=0)

    @field_validator("llm_provider", "embedding_provider", "db_dialect", mode="before")
    @classmethod
    def _normalise_choice(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _validate_chunking(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        return self

    @model_validator(mode="after")
    def _ensure_jwt_secret(self) -> "Settings":
        if self.jwt_secret_key.get_secret_value():
            return self
        if self.app_env.lower() != "local":
            raise ValueError("JWT_SECRET_KEY must be set when APP_ENV is not 'local'")
        logger.warning(
            "JWT_SECRET_KEY is not set; using an ephemeral key. "
            "Logins will be invalidated on every restart."
        )
        self.jwt_secret_key = SecretStr(secrets.token_urlsafe(48))
        return self

    @property
    def sql_chat_enabled(self) -> bool:
        """The SQL chat feature is only available when a database is configured."""
        return bool(self.db_host and self.db_name)

    @property
    def app_database(self) -> DatabaseConfig:
        """Connection details for the application database (falls back to ``DB_*``)."""
        if self.app_db_host:
            return DatabaseConfig(
                host=self.app_db_host,
                port=self.app_db_port,
                user=self.app_db_username,
                password=self.app_db_password.get_secret_value(),
                database=self.app_db_name,
            )
        return DatabaseConfig(
            host=self.db_host,
            port=self.db_port,
            user=self.db_username,
            password=self.db_password.get_secret_value(),
            database=self.db_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
