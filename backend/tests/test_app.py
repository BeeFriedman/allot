import pytest
from fastapi.testclient import TestClient

from allot.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/docs", "/redoc"])
def test_cdn_backed_docs_pages_are_disabled(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_environment_cannot_turn_on_telemetry(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("FASTAPI_OTEL_AUTO_CONFIGURE", "true")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:9")

    with TestClient(create_app()) as client:
        assert client.get("/api/health").status_code == 200

    # The exporter packages are not installed, so FastAPI logs a warning if it even
    # tries to set up exporting.
    assert "telemetry" not in caplog.text
