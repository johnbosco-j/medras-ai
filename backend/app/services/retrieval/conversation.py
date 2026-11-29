"""
Patient-isolated multi-turn conversational session memory.
Tracks active metric, active medication, last cited documents, and pending task
without leaking state across patients or sessions.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from threading import Lock
from typing import Deque, Dict, List, Optional


@dataclass
class ConversationTurn:
    question: str
    intent: str
    language: str
    active_metric: Optional[str] = None
    active_medication: Optional[str] = None
    cited_document_ids: List[str] = field(default_factory=list)
    pending_task_id: Optional[str] = None


class SessionMemoryStore:
    def __init__(self, max_turns: int = 8) -> None:
        self._max_turns = max_turns
        self._store: Dict[tuple[str, str], Deque[ConversationTurn]] = {}
        self._lock = Lock()

    def get_history(self, patient_id: str, session_id: str) -> List[ConversationTurn]:
        with self._lock:
            return list(self._store.get((patient_id, session_id), ()))

    def append_turn(self, patient_id: str, session_id: str, turn: ConversationTurn) -> None:
        with self._lock:
            key = (patient_id, session_id)
            if key not in self._store:
                self._store[key] = deque(maxlen=self._max_turns)
            self._store[key].append(turn)

    def clear_session(self, patient_id: str, session_id: Optional[str] = None) -> None:
        with self._lock:
            if session_id is None:
                keys = [k for k in self._store if k[0] == patient_id]
                for k in keys:
                    del self._store[k]
            else:
                self._store.pop((patient_id, session_id), None)

    def resolve_followup_context(self, patient_id: str, session_id: str) -> Dict[str, Optional[str]]:
        history = self.get_history(patient_id, session_id)
        if not history:
            return {"active_metric": None, "active_medication": None, "last_intent": None, "pending_task_id": None}
        latest = history[-1]
        active_metric = next((t.active_metric for t in reversed(history) if t.active_metric), None)
        active_med = next((t.active_medication for t in reversed(history) if t.active_medication), None)
        pending_task = next((t.pending_task_id for t in reversed(history) if t.pending_task_id), None)
        return {
            "active_metric": active_metric,
            "active_medication": active_med,
            "last_intent": latest.intent,
            "pending_task_id": pending_task,
        }


session_memory = SessionMemoryStore()
