"""
Qdrant vector store setup.

Two collections, same embedding provider, different purposes:
    knowledge_base — company services/policies/FAQs (search_services backend)
    user_memory    — per-user semantic chat memory (retrieve_past_context backend)
"""

from functools import lru_cache

from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams

from config import settings
from retrieval.embeddings import get_embeddings


@lru_cache
def get_qdrant_client() -> QdrantClient:
    if settings.qdrant_url:
        return QdrantClient(url=settings.qdrant_url)
    return QdrantClient(path=settings.qdrant_path)


def _ensure_collection(client: QdrantClient, name: str, vector_size: int) -> None:
    existing = {c.name for c in client.get_collections().collections}
    if name not in existing:
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )


def _embedding_dim() -> int:
    # Probe the embedding model once to determine vector size.
    sample = get_embeddings().embed_query("dimension probe")
    return len(sample)


@lru_cache
def get_kb_store() -> QdrantVectorStore:
    client = get_qdrant_client()
    _ensure_collection(client, settings.kb_collection_name, _embedding_dim())
    return QdrantVectorStore(
        client=client,
        collection_name=settings.kb_collection_name,
        embedding=get_embeddings(),
    )


@lru_cache
def get_memory_store() -> QdrantVectorStore:
    client = get_qdrant_client()
    _ensure_collection(client, settings.memory_collection_name, _embedding_dim())
    return QdrantVectorStore(
        client=client,
        collection_name=settings.memory_collection_name,
        embedding=get_embeddings(),
    )
