"""Sessions de comparaison en mémoire — aucune base de données.

Les octets des fichiers sont conservés le temps de la session (pour
pouvoir changer de feuille ou de ligne d'en-têtes) puis purgés :
expiration TTL à chaque accès, plafond de sessions simultanées, et
suppression explicite via l'API.
"""

import secrets
import threading
import time
from dataclasses import dataclass, field

from ecartbe import CompareResult, LoadedTable

TTL_SECONDS = 30 * 60
MAX_SESSIONS = 8


@dataclass
class Side:
    filename: str
    data: bytes
    sheets: list[str]
    table: LoadedTable


@dataclass
class Session:
    id: str
    sides: dict[str, Side]  # 'a' / 'b'
    touched: float = field(default_factory=time.monotonic)
    result: CompareResult | None = None
    result_meta: dict = field(default_factory=dict)


class SessionStore:
    def __init__(self, ttl: float = TTL_SECONDS, max_sessions: int = MAX_SESSIONS):
        self._ttl = ttl
        self._max = max_sessions
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()

    def create(self, sides: dict[str, Side]) -> Session:
        with self._lock:
            self._purge_locked()
            # plafond atteint : la session la plus ancienne cède sa place
            while len(self._sessions) >= self._max:
                oldest = min(self._sessions.values(), key=lambda s: s.touched)
                del self._sessions[oldest.id]
            session = Session(id=secrets.token_urlsafe(16), sides=sides)
            self._sessions[session.id] = session
            return session

    def get(self, session_id: str) -> Session | None:
        with self._lock:
            self._purge_locked()
            session = self._sessions.get(session_id)
            if session:
                session.touched = time.monotonic()
            return session

    def delete(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None

    def _purge_locked(self) -> None:
        now = time.monotonic()
        expired = [sid for sid, s in self._sessions.items()
                   if now - s.touched > self._ttl]
        for sid in expired:
            del self._sessions[sid]
