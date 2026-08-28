"""
In-memory session lifecycle manager.

Keeps a bounded deque of recent turns per session for fast context assembly
(the agent doesn't need to hit SQL on every turn), while `database.py`
persists the full durable history. Handles idle timeout and carryover of
context into a fresh session when the old one has expired.
"""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from config import settings
from persistence import database


@dataclass
class SessionState:
    session_id: str
    user_id: str
    history: deque = field(default_factory=lambda: deque(maxlen=settings.session_history_maxlen))
    last_active_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def touch(self) -> None:
        self.last_active_at = datetime.now(timezone.utc)
    
    def is_idle(self) -> bool:
        cutoff = timedelta(minutes=settings.session_idle_timeout_minutes)
        return datetime.now(timezone.utc) - self.last_active_at > cutoff
    
    def add_turn(self, role: str, content: str) -> None:
        self.history.append({"role": role, "content": content})
        self.touch()


class SessionManager:
    """Tracks active in-memory sessions keyed by user_id. On idle timeout,
    the old session is closed in the DB and a new one is opened, carrying
    over a short tail of prior context so the conversation doesn't feel
    like it restarted from zero."""
    
    CARRYOVER_TURNS = 4
    
    def __init__(self) -> None:
        self._active: dict[str, SessionState] = {}
        self._carryover_cache: dict[str, list[dict]] = {}
    
    def get_or_create(self, user_id: str) -> SessionState:
        state = self._active.get(user_id)
        
        if state is not None and state.is_idle():
            self._retire(state, carry_over=True)
            state = None
        
        if state is None:
            db_session = database.create_session(user_id=user_id)
            state = SessionState(session_id=db_session.session_id, user_id=user_id)
            
            # Seed the brand-new session's history with the carried-over
            # tail from the user's previous session, if one exists --
            # this is what makes a returning user not feel like the
            # conversation reset to zero after an idle timeout.
            carryover = self.pop_carryover(user_id)
            if carryover:
                state.history.extend(carryover)
            
            self._active[user_id] = state
        
        return state
    
    def record_turn(self, user_id: str, role: str, content: str) -> SessionState:
        state = self.get_or_create(user_id)
        state.add_turn(role, content)
        database.add_chat_message(
            session_id=state.session_id, user_id=user_id, role=role, content=content
        )
        database.touch_session(state.session_id)
        return state
    
    def end(self, user_id: str) -> None:
        state = self._active.pop(user_id, None)
        if state is not None:
            database.end_session(state.session_id)
    
    def _retire(self, state: SessionState, carry_over: bool) -> None:
        database.end_session(state.session_id)
        if carry_over:
            self._carryover_cache[state.user_id] = list(state.history)[-self.CARRYOVER_TURNS:]
        del self._active[state.user_id]
    
    def pop_carryover(self, user_id: str) -> Optional[list[dict]]:
        """Called right after get_or_create when a fresh session was just
        opened due to timeout, to seed the new agent context. "Pop" means
        it's also removed after being read, so it's only ever applied once."""
        return self._carryover_cache.pop(user_id, None)


session_manager = SessionManager()
