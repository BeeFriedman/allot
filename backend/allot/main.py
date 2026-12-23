from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from allot.crud import build_router
from allot.db import connect, database_path, migrate
from allot.resources import RESOURCES

# FastAPI ships OpenTelemetry hooks that environment variables can point at a remote
# server. Turning them off here means no environment setting can export budget data.
NO_TELEMETRY = {
    "auto_configure": False,
    "tracing": False,
    "metrics": False,
    "logs": False,
    "operation_spans": False,
}


@asynccontextmanager
async def open_database(app: FastAPI) -> AsyncIterator[None]:
    """Create or update the database before the first request."""
    app.state.database_path = database_path()
    conn = connect(app.state.database_path)
    try:
        migrate(conn)
    finally:
        conn.close()
    yield


def describe_invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    """Say what is wrong without echoing the input, as FastAPI does by default.

    The input can hold values JSON can't represent, such as NaN, which would turn the
    error response itself into a crash.
    """
    problems = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse({"detail": jsonable_encoder(problems)}, status_code=422)


def create_app() -> FastAPI:
    # FastAPI's built-in docs pages load their scripts from a CDN. Allot makes no
    # external network calls, so they are off. The schema is still served locally
    # at /openapi.json.
    app = FastAPI(
        title="Allot",
        docs_url=None,
        redoc_url=None,
        telemetry=NO_TELEMETRY,
        lifespan=open_database,
    )
    # A website can point its own domain at 127.0.0.1 to reach local servers through the
    # browser. Its requests still carry that domain as the host, so refuse any other.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    app.add_exception_handler(RequestValidationError, describe_invalid_request)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    for resource in RESOURCES:
        app.include_router(build_router(resource))

    return app


app = create_app()
