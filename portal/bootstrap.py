import json
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from portal.adapters.inbound.http import routes
from portal.adapters.outbound.identity import DEMO_ACCOUNTS, SESSION_SECONDS, DemoIdentity
from portal.adapters.outbound.otlp import FixtureTraces
from portal.adapters.outbound.sqlite import SqliteVersions
from portal.application.admin import Admin
from portal.domain.admin import Conflict, Forbidden, Missing


ROOT = Path(__file__).resolve().parent.parent


def create_app(database: Path | None = None) -> FastAPI:
    path = database if database is not None else Path(os.getenv("RELAY_DB_PATH", ROOT / "relay.sqlite3"))
    store = SqliteVersions(path)
    store.initialize(json.loads((ROOT / "fixtures" / "versions.json").read_text()))
    traces = FixtureTraces(json.loads((ROOT / "fixtures" / "traces.json").read_text()))
    identities = DemoIdentity()
    admin = Admin(store, traces, lambda: datetime.now(timezone.utc))
    app = FastAPI(title="Relay Customer Admin")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def prevent_private_caching(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Forbidden)
    @app.exception_handler(Conflict)
    @app.exception_handler(Missing)
    @app.exception_handler(ValueError)
    async def domain_error(request: Request, error: Exception) -> JSONResponse:
        status = {Forbidden: 403, Conflict: 409, Missing: 404, ValueError: 422}[type(error)]
        return JSONResponse({"detail": str(error)}, status_code=status)

    app.include_router(routes(admin, identities, identities.sign_in, DEMO_ACCOUNTS, SESSION_SECONDS))
    if (ROOT / "dist" / "index.html").is_file():
        app.mount("/", StaticFiles(directory=ROOT / "dist", html=True))
    return app
