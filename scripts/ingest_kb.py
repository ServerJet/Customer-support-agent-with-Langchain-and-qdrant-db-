"""
Manual knowledge-base ingestion.

Loads data/knowledge_base.json and pushes each entry into the Qdrant
knowledge_base collection via QdrantVectorStore.add_texts().

Run with: python -m scripts.ingest_kb
"""

import json
from pathlib import Path
import re

from retrieval.vector_store import get_kb_store

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "knowledge_base.json"


def ingest() -> None:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        entries = json.load(f)
    
    texts = []
    metadatas = []
    for entry in entries:
        # Each entry is expected to have at least a "content" field; any
        # other keys (e.g. "category", "title") are kept as metadata.
        content = entry.get("content") or entry.get("text") or ""
        if not content:
            continue
        texts.append(content)
        metadatas.append({k: v for k, v in entry.items() if k not in ("content", "text")})
    
    store = get_kb_store()
    store.client.delete_collection(collection_name=store.collection_name)
    
    # get_kb_store() is @lru_cache'd, so calling it again would normally
    # just return the same cached object pointing at the now-deleted
    # collection. Clearing the cache forces it to actually re-run
    # _ensure_collection() and recreate the collection before we write to it.
    get_kb_store.cache_clear()
    store = get_kb_store()
    
    ids = store.add_texts(texts=texts, metadatas=metadatas)
    print(f"Ingested {len(ids)} knowledge base entries into Qdrant.")


if __name__ == "__main__":
    ingest()
