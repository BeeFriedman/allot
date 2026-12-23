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
