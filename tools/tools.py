"""
Agent-facing tools — the ONLY surface the LLM can call.

    search_services              — KB semantic search
    register_complaint           — file a new complaint
    check_complaint_status       — read-only status lookup
    retrieve_past_context        — cross-session semantic recall
    list_my_complaints           — user's own complaints, filterable
    update_complaint_description — append (default) or replace, status untouched

Deliberately excluded (see admin/admin.py): list_all_complaints,
change_complaint_status, get_complaint_history, list_all_sessions.
The LLM has no code path to reach any of those.

Each tool pulls `user_id` from the LangChain tool call's injected config
rather than trusting an LLM-supplied argument — this is what keeps
list_my_complaints / update_complaint_description scoped to the caller's
own data even though the LLM decides when to call them.
"""

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import InjectedToolArg, tool
from typing_extensions import Annotated

from persistence import database
from persistence.models import ComplaintStatus, UpdateMode
from retrieval.memory import retrieve_past_context as _retrieve_past_context
from retrieval.rag import search_knowledge_base
from schemas.schemas import (
    CheckComplaintStatusArgs,
    ListMyComplaintsArgs,
    RegisterComplaintArgs,
    RetrievePastContextArgs,
    SearchServicesArgs,
    UpdateComplaintDescriptionArgs,
)


def _user_id_from_config(config: RunnableConfig) -> str:
    user_id = (config.get("configurable") or {}).get("user_id")
    if not user_id:
        raise ValueError("user_id missing from run config — cannot scope this tool call")
    return user_id


@tool("search_services", args_schema=SearchServicesArgs)
def search_services(query: str) -> list[str]:
    """Search the company knowledge base (services, policies, FAQs) for
    information relevant to the user's question."""
    return search_knowledge_base(query)


@tool("register_complaint", args_schema=RegisterComplaintArgs)
def register_complaint(description: str, config: Annotated[RunnableConfig, InjectedToolArg]) -> dict:
    """File a new complaint for the current user and return its complaint number."""
    user_id = _user_id_from_config(config)
    complaint = database.register_complaint(user_id=user_id, description=description)
    return {
        "complaint_number": complaint.complaint_number,
        "status": complaint.status.value,
    }


@tool("check_complaint_status", args_schema=CheckComplaintStatusArgs)
def check_complaint_status(
    complaint_number: str, config: Annotated[RunnableConfig, InjectedToolArg]
) -> dict:
    """Look up the current status and description of a complaint by number.
    Only returns the complaint if it belongs to the current user."""
    user_id = _user_id_from_config(config)
    complaint = database.get_complaint(complaint_number)
    if complaint is None or complaint.user_id != user_id:
        return {"error": "No complaint found with that number for this user."}
    return {
        "complaint_number": complaint.complaint_number,
        "status": complaint.status.value,
        "description": complaint.description,
        "updated_at": complaint.updated_at.isoformat(),
    }


@tool("retrieve_past_context", args_schema=RetrievePastContextArgs)
def retrieve_past_context(query: str, config: Annotated[RunnableConfig, InjectedToolArg]) -> list[str]:
    """Semantically search the current user's past conversations for
    relevant context (e.g. something they mentioned in an earlier session)."""
    user_id = _user_id_from_config(config)
    return _retrieve_past_context(user_id=user_id, query=query)


@tool("list_my_complaints", args_schema=ListMyComplaintsArgs)
def list_my_complaints(
    config: Annotated[RunnableConfig, InjectedToolArg],
    status: ComplaintStatus | None = None,
    description_contains: str | None = None,
) -> list[dict]:
    """List the current user's own complaints, optionally filtered by
    status and/or a keyword in the description."""
    user_id = _user_id_from_config(config)
    complaints = database.list_complaints_for_user(
        user_id=user_id, status=status, description_contains=description_contains
    )
    return [
        {
            "complaint_number": c.complaint_number,
            "status": c.status.value,
            "description": c.description,
            "updated_at": c.updated_at.isoformat(),
        }
        for c in complaints
    ]


@tool("update_complaint_description", args_schema=UpdateComplaintDescriptionArgs)
def update_complaint_description(
    complaint_number: str,
    new_text: str,
    config: Annotated[RunnableConfig, InjectedToolArg],
    mode: str = "append",
) -> dict:
    """Update a complaint's description. mode='append' (default) adds
    new_text without losing anything already there. mode='replace' fully
    overwrites the description — only use this on the user's explicit
    request. Status is never changed by this tool."""
    user_id = _user_id_from_config(config)

    existing = database.get_complaint(complaint_number)
    if existing is None or existing.user_id != user_id:
        return {"error": "No complaint found with that number for this user."}

    updated = database.update_complaint_description(
        complaint_number=complaint_number,
        new_text=new_text,
        mode=UpdateMode(mode),
        user_id=user_id,
    )
    return {
        "complaint_number": updated.complaint_number,
        "description": updated.description,
        "status": updated.status.value,
        "updated_at": updated.updated_at.isoformat(),
    }


ALL_TOOLS = [
    search_services,
    register_complaint,
    check_complaint_status,
    retrieve_past_context,
    list_my_complaints,
    update_complaint_description,
]
