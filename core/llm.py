"""
Chat model provider wrapper.

`get_chat_model()` reads a single config string (settings.chat_model_string,
e.g. "groq:openai/gpt-oss-120b", "anthropic:claude-sonnet-4-6",
"openai:gpt-4o-mini") via LangChain's `init_chat_model()`. Swapping providers
is a one-line .env edit — nothing else in the app references a provider SDK
directly.
"""

from functools import lru_cache

from langchain.chat_models import init_chat_model

from config import settings


@lru_cache
def get_chat_model(temperature: float = 0.2):
    """Returns a LangChain chat model instance configured from
    settings.chat_model_string."""
    kwargs = {}
    if settings.chat_model_string.startswith("groq:") and settings.groq_api_key:
        kwargs["api_key"] = settings.groq_api_key
    elif settings.chat_model_string.startswith("openai:") and settings.openai_api_key:
        kwargs["api_key"] = settings.openai_api_key
    elif settings.chat_model_string.startswith("anthropic:") and settings.anthropic_api_key:
        kwargs["api_key"] = settings.anthropic_api_key

    return init_chat_model(settings.chat_model_string, temperature=temperature, **kwargs)