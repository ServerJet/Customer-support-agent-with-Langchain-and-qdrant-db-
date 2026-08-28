"""
FastAPI entrypoint.

Endpoints:
    POST /chat                       — send a message, get the agent's reply
    GET  /complaint/{complaint_number} — fetch a single complaint (scoped by user_id query param)
"""

from fastapi import FastAPI, HTTPException, Query

from core.agent import run_agent_turn
from persistence import database
from persistence.database import init_db
from schemas.schemas import ChatRequest, ChatResponse, ComplaintResponse

app = FastAPI(title="Support Agent API")


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    reply = run_agent_turn(user_id=request.user_id, message=request.message)
    from persistence import session_manager

    state = session_manager.get_or_create(request.user_id)
    return ChatResponse(session_id=state.session_id, reply=reply)


@app.get("/complaint/{complaint_number}", response_model=ComplaintResponse)
def get_complaint(complaint_number: str, user_id: str = Query(...)) -> ComplaintResponse:
    complaint = database.get_complaint(complaint_number)
    if complaint is None or complaint.user_id != user_id:
        raise HTTPException(status_code=404, detail="Complaint not found")
    return ComplaintResponse(
        complaint_number=complaint.complaint_number,
        user_id=complaint.user_id,
        description=complaint.description,
        status=complaint.status,
        created_at=complaint.created_at.isoformat(),
        updated_at=complaint.updated_at.isoformat(),
    )
