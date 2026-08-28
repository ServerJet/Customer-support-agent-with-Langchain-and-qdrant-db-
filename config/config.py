"""
Central configuration singleton.

Model provider swapping is done purely through config strings consumed by
LangChain's `init_chat_model()` / `init_embeddings()` helpers — changing
providers is a one-line .env edit, no code changes required anywhere else
in the app.

Examples of valid model strings (provider:model):
    chat_model_string      = "groq:openai/gpt-oss-120b"
    chat_model_string       = "anthropic:claude-sonnet-4-6"
    chat_model_string       = "openai:gpt-4o-mini"
    embedding_model_string  = "ollama:mxbai-embed-large"
    embedding_model_string  = "openai:text-embedding-3-small"
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --- Model providers (swappable via init_chat_model / init_embeddings) ---
    chat_model_string: str = "groq:openai/gpt-oss-120b"
    embedding_model_string: str = "ollama:mxbai-embed-large"

    # --- Provider API keys (only the ones you're using need to be set) ---
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    groq_api_key: str | None = None

    # --- Vector store ---
    qdrant_path: str = "./qdrant_data"
    qdrant_url: str | None = None  # set instead of qdrant_path for remote Qdrant
    kb_collection_name: str = "knowledge_base"
    memory_collection_name: str = "user_memory"

    # --- Relational database ---
    database_url: str = "sqlite:///./support_agent.db"

    # --- Session behavior ---
    session_idle_timeout_minutes: int = 30
    session_history_maxlen: int = 50

    # --- App ---
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
