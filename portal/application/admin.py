from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from portal.domain.admin import (
    Actor, Kind, Missing, State, Trace, Value, Version, config_content, prompt_content,
)


class VersionStore(Protocol):
    def history(self, tenant: str, kind: Kind) -> list[Version]: ...

    def append(
        self, tenant: str, kind: Kind, expected_version: int, version: Version
    ) -> Version: ...


class TraceSource(Protocol):
    def list(self, tenant: str) -> tuple[Trace, ...]: ...


class IdentitySource(Protocol):
    def verify(self, credential: str) -> Actor | None: ...


class Admin:
    def __init__(
        self, versions: VersionStore, traces: TraceSource, clock: Callable[[], datetime]
    ) -> None:
        self.versions = versions
        self.traces = traces
        self.clock = clock

    def history(self, actor: Actor, kind: Kind) -> list[Version]:
        return self.versions.history(actor.tenant, kind)

    def publish_prompt(self, actor: Actor, expected_version: int, body: str) -> Version:
        actor.require_editor()
        return self._append(actor, "prompt", expected_version, prompt_content(body))

    def publish_config(
        self, actor: Actor, expected_version: int, model: str, temperature: float,
        max_tokens: int, timeout_ms: int,
    ) -> Version:
        actor.require_editor()
        return self._append(
            actor, "config", expected_version,
            config_content(model, temperature, max_tokens, timeout_ms),
        )

    def _append(
        self, actor: Actor, kind: Kind, expected_version: int, content: dict[str, Value],
        restored_from: int | None = None,
    ) -> Version:
        version = Version(
            number=expected_version + 1,
            actor=actor.name,
            changed_at=self.clock().isoformat(),
            content=content,
            restored_from=restored_from,
        )
        return self.versions.append(actor.tenant, kind, expected_version, version)

    def rollback(self, actor: Actor, kind: Kind, expected_version: int, target: int) -> Version:
        actor.require_editor()
        for version in self.history(actor, kind):
            if version.number == target and target < expected_version:
                return self._append(actor, kind, expected_version, version.content, target)
        raise Missing("Previous version not found.")

    def list_traces(self, actor: Actor, status: State | None, query: str) -> tuple[Trace, ...]:
        term = query.strip().lower()
        return tuple(
            trace for trace in self.traces.list(actor.tenant)
            if (status is None or trace.status == status)
            and (not term or term in trace.id or term in trace.name.lower())
        )

    def trace(self, actor: Actor, trace_id: str) -> Trace:
        for trace in self.traces.list(actor.tenant):
            if trace.id == trace_id:
                return trace
        raise Missing("Trace not found.")
