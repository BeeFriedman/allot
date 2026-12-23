from fastapi import FastAPI

# FastAPI ships OpenTelemetry hooks that environment variables can point at a remote
# server. Turning them off here means no environment setting can export budget data.
NO_TELEMETRY = {
    "auto_configure": False,
    "tracing": False,
    "metrics": False,
    "logs": False,
    "operation_spans": False,
}


def create_app() -> FastAPI:
    # FastAPI's built-in docs pages load their scripts from a CDN. Allot makes no
    # external network calls, so they are off. The schema is still served locally
    # at /openapi.json.
    app = FastAPI(title="Allot", docs_url=None, redoc_url=None, telemetry=NO_TELEMETRY)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
