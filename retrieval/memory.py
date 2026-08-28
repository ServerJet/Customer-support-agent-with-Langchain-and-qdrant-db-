"""
Per-user semantic chat memory. Backend for the `retrieve_past_context` agent tool.

Every persisted chat turn is also embedded and stored here (keyed by
user_id in metadata) so a user's past conversations — even from long-ended
sessions — can be recalled semantically rather than only via the recent
rolling window in session_manager.
"""

from langchain_core.documents import Document
from qdrant_client.models import Filter, FieldCondition, MatchValue
from retrieval.vector_store import get_memory_store



def index_chat_turn(user_id: str, session_id: str, role: str, content: str) -> None:
    store = get_memory_store()
    doc = Document(
        page_content=content,
        metadata={"user_id": user_id, "session_id": session_id, "role": role},
    )
    store.add_documents([doc])


def retrieve_past_context(user_id: str, query: str, k: int = 4) -> list[str]:
    """Semantic search over this user's past chat turns only."""
    store = get_memory_store()
    docs = store.similarity_search(
    query, k=k,
    filter=Filter(must=[FieldCondition(key="metadata.user_id", match=MatchValue(value=user_id))])
    )
    return [doc.page_content for doc in docs]
