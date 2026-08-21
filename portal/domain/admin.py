from dataclasses import dataclass
from typing import Literal


Kind = Literal["prompt", "config"]
State = Literal["ok", "error"]
Value = str | int | float | bool


class Forbidden(Exception):
    pass


class Missing(Exception):
    pass


class Conflict(Exception):
    pass


@dataclass(frozen=True)
class Actor:
    id: str
    name: str
    tenant: str
    workspace: str
    role: Literal["admin", "viewer"]

    @property
    def can_edit(self) -> bool:
        return self.role == "admin"

    def require_editor(self) -> None:
        if not self.can_edit:
            raise Forbidden("Workspace administrators can publish and roll back changes.")


@dataclass(frozen=True)
class Version:
    number: int
    actor: str
    changed_at: str
    content: dict[str, Value]
    restored_from: int | None = None


@dataclass(frozen=True)
class Span:
    id: str
    parent_id: str | None
    name: str
    start_ms: float
    duration_ms: float
    status: State
    attributes: dict[str, Value]


@dataclass(frozen=True)
class Trace:
    id: str
    name: str
    started_at: str
    duration_ms: float
    status: State
    spans: tuple[Span, ...]


def prompt_content(body: str) -> dict[str, Value]:
    if not body.strip() or len(body) > 10_000:
        raise ValueError("Prompt text must contain 1 to 10,000 characters.")
    return {"body": body}


def config_content(model: str, temperature: float, max_tokens: int, timeout_ms: int) -> dict[str, Value]:
    if model not in {"relay-small", "relay-large"}:
        raise ValueError("Select a supported model.")
    if not 0 <= temperature <= 1 or not 1 <= max_tokens <= 4096 or not 100 <= timeout_ms <= 60_000:
        raise ValueError("Use temperature 0 to 1, output tokens 1 to 4096, and timeout 100 to 60000 ms.")
    return {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "timeout_ms": timeout_ms,
    }
