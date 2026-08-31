"""
All SQL CRUD operations.

Notable functions:
    update_complaint_description()  — append (default) or replace,
                                        always writes a full ComplaintUpdateLog
                                        row before mutating live state
    get_complaint_history()         — admin-only read of the full audit trail
"""

from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import Session as SASession
from sqlalchemy.orm import sessionmaker

from config import settings
from persistence.models import (
    Base,
    ChatMessageRecord,
    Complaint,
    ComplaintStatus,
    ComplaintUpdateLog,
    Session as SessionModel,
    UpdateMode,
)

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_db() -> Generator[SASession, None, None]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# --------------------------------------------------------------------------
# Complaints — agent-facing CRUD
# --------------------------------------------------------------------------

def register_complaint(user_id: str, description: str) -> Complaint:
    with get_db() as db:
        complaint = Complaint(user_id=user_id, description=description)
        db.add(complaint)
        db.flush()
        db.refresh(complaint)
        db.expunge(complaint)
        return complaint


def get_complaint(complaint_number: str) -> Optional[Complaint]:
    with get_db() as db:
        complaint = db.get(Complaint, complaint_number)
        if complaint:
            db.expunge(complaint)
        return complaint


def list_complaints_for_user(
    user_id: str,
    status: Optional[ComplaintStatus] = None,
    description_contains: Optional[str] = None,
) -> list[Complaint]:
    with get_db() as db:
        query = db.query(Complaint).filter(Complaint.user_id == user_id)
        if status is not None:
            query = query.filter(Complaint.status == status)
        if description_contains:
            query = query.filter(Complaint.description.ilike(f"%{description_contains}%"))
        results = query.order_by(Complaint.updated_at.desc()).all()
        for r in results:
            db.expunge(r)
        return results


def update_complaint_description(
    complaint_number: str,
    new_text: str,
    mode: UpdateMode | str,
    user_id: str,
) -> Complaint:
    """
    1. Fetch the current complaint, read its current description.
    2. Compute the resulting description (append or full replace).
    3. Write a ComplaintUpdateLog row capturing previous + new text, mode,
       who changed it, and when — BEFORE mutating live state.
    4. Update complaints.description (+ updated_at) to the new value.
    5. Return the updated complaint.

    Status is never touched here — that boundary is owned by admin-only
    change_complaint_status().
    """
    if isinstance(mode, str):
        mode = UpdateMode(mode)

    with get_db() as db:
        complaint = db.get(Complaint, complaint_number)
        if complaint is None:
            raise ValueError(f"No complaint found with number {complaint_number!r}")

        previous_description = complaint.description

        if mode == UpdateMode.APPEND:
            new_description = f"{previous_description}\n\n---\n{new_text}"
        else:  # REPLACE
            new_description = new_text

        log_row = ComplaintUpdateLog(
            complaint_number=complaint_number,
            previous_description=previous_description,
            new_description=new_description,
            mode=mode,
            changed_by=user_id,
            changed_at=datetime.now(timezone.utc),
        )
        db.add(log_row)

        complaint.description = new_description
        complaint.updated_at = datetime.now(timezone.utc)

        db.flush()
        db.refresh(complaint)
        db.expunge(complaint)
        return complaint


# --------------------------------------------------------------------------
# Admin-only reads — never called from tools/tools.py
# --------------------------------------------------------------------------

def get_complaint_history(complaint_number: str) -> list[ComplaintUpdateLog]:
    """Full chronological audit trail for a complaint. Admin-only —
    exposes changed_by / previous_description across all users."""
    with get_db() as db:
        rows = (
            db.query(ComplaintUpdateLog)
            .filter(ComplaintUpdateLog.complaint_number == complaint_number)
            .order_by(ComplaintUpdateLog.changed_at.asc())
            .all()
        )
        for r in rows:
            db.expunge(r)
        return rows


def list_all_complaints(status: Optional[ComplaintStatus] = None) -> list[Complaint]:
    with get_db() as db:
        query = db.query(Complaint)
        if status is not None:
            query = query.filter(Complaint.status == status)
        results = query.order_by(Complaint.updated_at.desc()).all()
        for r in results:
            db.expunge(r)
        return results


def change_complaint_status(complaint_number: str, new_status: ComplaintStatus | str) -> Complaint:
    if isinstance(new_status, str):
        new_status = ComplaintStatus(new_status)
    with get_db() as db:
        complaint = db.get(Complaint, complaint_number)
        if complaint is None:
            raise ValueError(f"No complaint found with number {complaint_number!r}")
        complaint.status = new_status
        complaint.updated_at = datetime.now(timezone.utc)
        db.flush()
        db.refresh(complaint)
        db.expunge(complaint)
        return complaint


# --------------------------------------------------------------------------
# Sessions & chat messages
# --------------------------------------------------------------------------

def create_session(user_id: str) -> SessionModel:
    with get_db() as db:
        session = SessionModel(user_id=user_id)
        db.add(session)
        db.flush()
        db.refresh(session)
        db.expunge(session)
        return session


def touch_session(session_id: str) -> None:
    with get_db() as db:
        session = db.get(SessionModel, session_id)
        if session:
            session.last_active_at = datetime.now(timezone.utc)


def end_session(session_id: str) -> None:
    with get_db() as db:
        session = db.get(SessionModel, session_id)
        if session:
            session.ended_at = datetime.now(timezone.utc)


def list_all_sessions(user_id: Optional[str] = None) -> list[SessionModel]:
    with get_db() as db:
        query = db.query(SessionModel)
        if user_id:
            query = query.filter(SessionModel.user_id == user_id)
        results = query.order_by(SessionModel.started_at.desc()).all()
        for r in results:
            db.expunge(r)
        return results


def add_chat_message(session_id: str, user_id: str, role: str, content: str) -> ChatMessageRecord:
    with get_db() as db:
        msg = ChatMessageRecord(session_id=session_id, user_id=user_id, role=role, content=content)
        db.add(msg)
        db.flush()
        db.refresh(msg)
        db.expunge(msg)
        return msg


def get_session_messages(session_id: str) -> list[ChatMessageRecord]:
    with get_db() as db:
        results = (
            db.query(ChatMessageRecord)
            .filter(ChatMessageRecord.session_id == session_id)
            .order_by(ChatMessageRecord.created_at.asc())
            .all()
        )
        for r in results:
            db.expunge(r)
        return results
