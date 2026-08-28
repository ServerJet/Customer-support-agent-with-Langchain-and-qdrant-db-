"""
SQLAlchemy ORM models.

Tables:
    Complaint             — live/current state of a complaint (fast reads)
    ComplaintUpdateLog     — permanent, unbroken audit trail of every
                              description edit (append or replace), never
                              deletes; full previous/new snapshots
    Session               — chat session lifecycle bookkeeping
    ChatMessageRecord      — persisted chat turns for a session
"""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid_str() -> str:
    return str(uuid.uuid4())


class ComplaintStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class UpdateMode(str, enum.Enum):
    APPEND = "append"
    REPLACE = "replace"


class Complaint(Base):
    """Live, current-state row. `description` always reflects the latest
    text — fast to read for check_complaint_status / list_my_complaints.
    Full edit history lives in ComplaintUpdateLog, never here."""

    __tablename__ = "complaints"

    complaint_number = Column(String, primary_key=True, default=_uuid_str)
    user_id = Column(String, index=True, nullable=False)
    description = Column(Text, nullable=False)
    status = Column(Enum(ComplaintStatus), default=ComplaintStatus.OPEN, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    update_logs = relationship(
        "ComplaintUpdateLog",
        back_populates="complaint",
        order_by="ComplaintUpdateLog.changed_at",
        cascade="all, delete-orphan",
    )


class ComplaintUpdateLog(Base):
    """Permanent, tamper-evident audit trail. Every description change —
    append or replace — writes a full before/after snapshot here.
    Nothing is ever deleted; a 'replace' is superseded, not erased."""

    __tablename__ = "complaint_update_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    complaint_number = Column(
        String, ForeignKey("complaints.complaint_number"), index=True, nullable=False
    )
    previous_description = Column(Text, nullable=False)
    new_description = Column(Text, nullable=False)
    mode = Column(Enum(UpdateMode), nullable=False)
    changed_by = Column(String, nullable=False)  # user_id
    changed_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    complaint = relationship("Complaint", back_populates="update_logs")


class Session(Base):
    """Chat session lifecycle: idle timeout + carryover bookkeeping."""

    __tablename__ = "sessions"

    session_id = Column(String, primary_key=True, default=_uuid_str)
    user_id = Column(String, index=True, nullable=False)
    started_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    last_active_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)

    messages = relationship(
        "ChatMessageRecord",
        back_populates="session",
        order_by="ChatMessageRecord.created_at",
        cascade="all, delete-orphan",
    )


class ChatMessageRecord(Base):
    """A single persisted chat turn, tied to a session."""

    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, ForeignKey("sessions.session_id"), index=True, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    role = Column(String, nullable=False)  # "user" | "assistant" | "tool"
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    session = relationship("Session", back_populates="messages")
