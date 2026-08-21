from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from portal.domain.admin import Actor


DEMO_ACCOUNTS = {
    "maya": Actor("maya", "Maya Chen", "meridian", "Meridian Supply", "admin"),
    "elliot": Actor("elliot", "Elliot Stone", "meridian", "Meridian Supply", "viewer"),
    "riley": Actor("riley", "Riley Brooks", "juniper", "Juniper Logistics", "admin"),
}
SESSION_SECONDS = 8 * 60 * 60


class DemoIdentity:
    """Loopback-only sessions for named fictional accounts."""

    def __init__(self) -> None:
        self.sessions: dict[str, tuple[Actor, float]] = {}
        self.lock = Lock()

    def sign_in(self, account_id: str, old_credential: str | None) -> str:
        credential = token_urlsafe(32)
        key = sha256(credential.encode()).hexdigest()
        now = monotonic()
        with self.lock:
            if old_credential:
                self.sessions.pop(sha256(old_credential.encode()).hexdigest(), None)
            self.sessions = {item: session for item, session in self.sessions.items() if session[1] > now}
            self.sessions[key] = (DEMO_ACCOUNTS[account_id], now + SESSION_SECONDS)
        return credential

    def verify(self, credential: str) -> Actor | None:
        with self.lock:
            session = self.sessions.get(sha256(credential.encode()).hexdigest())
        return session[0] if session and session[1] > monotonic() else None
