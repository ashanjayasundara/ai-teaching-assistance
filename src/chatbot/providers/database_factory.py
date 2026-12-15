from langchain_community.utilities.sql_database import SQLDatabase
from chatbot.core.config import settings


def create_database() -> SQLDatabase:
    dialect = settings.DB_DIALECT.lower()

    if dialect == "postgresql":
        return SQLDatabase.from_uri(
            f"postgresql+psycopg://{settings.DB_USERNAME}:{settings.DB_PASSWORD}@{settings.DB_HOST}/{settings.DB_SCHEMA}"
        )

    else:
        raise ValueError(f"Unsupported LLM provider: {dialect}")
