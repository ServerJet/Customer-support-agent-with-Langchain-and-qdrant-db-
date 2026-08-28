"""
Embeddings provider wrapper.

Mirrors core/llm.py's pattern: `init_embeddings()` reads a single config
string (e.g. "ollama:mxbai-embed-large", "openai:text-embedding-3-small")
so switching embedding providers never touches calling code.
"""

from functools import lru_cache

from langchain.embeddings import init_embeddings

from config import settings


@lru_cache
def get_embeddings():
    """Returns a LangChain Embeddings instance configured from
    settings.embedding_model_string."""
    return init_embeddings(settings.embedding_model_string)
