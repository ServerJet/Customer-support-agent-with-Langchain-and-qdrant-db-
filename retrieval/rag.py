"""
Knowledge base semantic search. Backend for the `search_services` agent tool.
"""

from retrieval.vector_store import get_kb_store


def search_knowledge_base(query: str, k: int = 4) -> list[str]:
    """Returns the top-k most relevant KB snippets for a natural-language query."""
    store = get_kb_store()
    docs = store.similarity_search(query, k=k)
    return [doc.page_content for doc in docs]
