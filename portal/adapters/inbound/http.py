from collections.abc import Callable
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from portal.application.admin import Admin, IdentitySource
from portal.domain.admin import Actor, Conflict, Forbidden, Kind, Missing, State


SESSION = "relay_session"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SignIn(Input):
    account: str


class Revision(Input):
    expected_version: int = Field(ge=1)


class PromptChange(Revision):
    body: str = Field(max_length=10_000)


class ConfigurationChange(Revision):
    model: str
    temperature: float
    max_tokens: int
    timeout_ms: int


class Rollback(Revision):
    version: int = Field(ge=1)


def require_local(request: Request) -> None:
    if request.client is None or request.client.host not in {"127.0.0.1", "::1"}:
        raise HTTPException(404, "Local demo sign-in is unavailable.")


def verify_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin != f"{request.url.scheme}://{request.headers.get('host')}":
        raise HTTPException(403, "The request origin does not match this portal.")


def routes(
    admin: Admin, identities: IdentitySource, sign_in: Callable[[str, str | None], str],
    accounts: dict[str, Actor], session_seconds: int,
) -> APIRouter:
    router = APIRouter(prefix="/api")

    def current_actor(request: Request) -> Actor:
        credential = request.cookies.get(SESSION)
        actor = identities.verify(credential) if credential else None
        if actor is None:
            raise HTTPException(401, "Sign in to continue.")
        return actor

    @router.get("/demo/accounts", dependencies=[Depends(require_local)])
    def demo_accounts() -> list[Actor]:
        return list(accounts.values())

    @router.post(
        "/session",
        dependencies=[Depends(require_local), Depends(verify_origin)],
    )
    def create_session(body: SignIn, request: Request, response: Response) -> Actor:
        if body.account not in accounts:
            raise HTTPException(404, "Demo account not found.")
        credential = sign_in(body.account, request.cookies.get(SESSION))
        response.set_cookie(
            SESSION, credential, httponly=True, samesite="strict", max_age=session_seconds,
            secure=request.url.scheme == "https",
        )
        return accounts[body.account]

    @router.get("/session")
    def session(actor: Annotated[Actor, Depends(current_actor)]) -> Actor:
        return actor

    @router.get("/versions/{kind}")
    def versions(kind: Kind, actor: Annotated[Actor, Depends(current_actor)]) -> dict:
        return {"versions": [asdict(version) for version in admin.history(actor, kind)]}

    @router.put("/versions/prompt", dependencies=[Depends(verify_origin)])
    def publish_prompt(
        body: PromptChange, actor: Annotated[Actor, Depends(current_actor)]
    ) -> dict:
        return asdict(admin.publish_prompt(actor, body.expected_version, body.body))

    @router.put("/versions/config", dependencies=[Depends(verify_origin)])
    def publish_config(
        body: ConfigurationChange, actor: Annotated[Actor, Depends(current_actor)]
    ) -> dict:
        return asdict(admin.publish_config(
            actor, body.expected_version, body.model, body.temperature, body.max_tokens, body.timeout_ms
        ))

    @router.post("/versions/{kind}/rollback", dependencies=[Depends(verify_origin)])
    def rollback(
        kind: Kind, body: Rollback, actor: Annotated[Actor, Depends(current_actor)]
    ) -> dict:
        return asdict(admin.rollback(actor, kind, body.expected_version, body.version))

    @router.get("/traces")
    def traces(
        actor: Annotated[Actor, Depends(current_actor)],
        status: State | None = None,
        q: Annotated[str, Query(max_length=100)] = "",
    ) -> dict:
        return {"traces": [
            {
                "id": trace.id,
                "name": trace.name,
                "started_at": trace.started_at,
                "duration_ms": trace.duration_ms,
                "status": trace.status,
                "span_count": len(trace.spans),
            }
            for trace in admin.list_traces(actor, status, q)
        ]}

    @router.get("/traces/{trace_id}")
    def trace(trace_id: str, actor: Annotated[Actor, Depends(current_actor)]) -> dict:
        return asdict(admin.trace(actor, trace_id))

    return router
