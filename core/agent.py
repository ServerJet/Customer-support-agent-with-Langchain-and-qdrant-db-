"""
Agent orchestration.

Builds the system prompt, wires up the 6 agent-facing tools, and runs the
LangChain agent against a user's message — integrating with the session
manager for rolling context and with retrieval/memory.py for cross-session
recall.

The agent's tool surface is deliberately narrow: it can search the KB,
manage the *current user's own* complaints, and recall past context. It
has no access to admin/admin.py — status changes and cross-user history
are structurally unreachable from here.
"""

from langchain.agents import create_agent

from core.llm import get_chat_model
from persistence import session_manager
from retrieval.memory import index_chat_turn
from tools.tools import ALL_TOOLS

SYSTEM_PROMPT = """\
You are a customer support agent for our company. Be concise, empathetic, and accurate.

You can:
- Answer questions about services/policies/FAQs using search_services (always prefer this over guessing).
- File new complaints with register_complaint.
- Look up a complaint's status with check_complaint_status.
- List the current user's own complaints with list_my_complaints.
- Recall relevant past context from this user's earlier conversations with retrieve_past_context.
- Update a complaint's description with update_complaint_description.
    - Default to mode="append" — this preserves everything the user already said.
    - Only use mode="replace" if the user explicitly asks to replace/overwrite the description,
        and briefly confirm with them first, since it supersedes the prior text
        (though it remains recoverable in the audit history — you cannot access that history yourself).

You cannot change a complaint's status, and you cannot see other users' complaints or data —
those actions are handled by human staff only. If asked, explain that a status change or
cross-user lookup needs to go through support staff.
"""


def build_agent():
    model = get_chat_model()
    return create_agent(model=model, tools=ALL_TOOLS, system_prompt=SYSTEM_PROMPT)


_agent = None


def get_agent():
    global _agent
    if _agent is None:
        _agent = build_agent()
    return _agent


def run_agent_turn(user_id: str, message: str) -> str:
    """Runs one turn of the conversation for a given user, handling
    session bookkeeping and memory indexing around the agent call."""
    state = session_manager.get_or_create(user_id)

    session_manager.record_turn(user_id, role="user", content=message)
    index_chat_turn(user_id=user_id, session_id=state.session_id, role="user", content=message)

    agent = get_agent()
    history = list(state.history)  # includes the just-added user turn

    result = agent.invoke(
        {"messages": [{"role": h["role"], "content": h["content"]} for h in history]},
        config={"configurable": {"user_id": user_id, "session_id": state.session_id}},
    )

    reply = result["messages"][-1].content

    session_manager.record_turn(user_id, role="assistant", content=reply)
    index_chat_turn(user_id=user_id, session_id=state.session_id, role="assistant", content=reply)

    return reply
