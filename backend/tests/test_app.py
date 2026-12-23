from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from allot.main import create_app


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/docs", "/redoc"])
def test_cdn_backed_docs_pages_are_disabled(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_schema_is_served_locally(client: TestClient) -> None:
    assert "/api/members" in client.get("/openapi.json").json()["paths"]


def test_data_survives_a_restart(database_file: Path) -> None:
    assert not database_file.exists()
    with TestClient(create_app(), base_url="http://127.0.0.1") as first:
        first.post("/api/members", json={"name": "Alex Example"})

    with TestClient(create_app(), base_url="http://127.0.0.1") as second:
        assert [m["name"] for m in second.get("/api/members").json()] == ["Alex Example"]


@pytest.mark.parametrize(
    ("host", "status"),
    [("127.0.0.1:8000", 200), ("localhost:5173", 200), ("evil.example", 400)],
)
def test_only_local_host_names_are_served(client: TestClient, host: str, status: int) -> None:
    assert client.get("/api/members", headers={"host": host}).status_code == status


@pytest.mark.parametrize("content_type", ["text/plain", "application/x-www-form-urlencoded", None])
def test_other_websites_cannot_post_without_a_preflight(
    client: TestClient, content_type: str | None
) -> None:
    # Browsers let any site send these content types to 127.0.0.1 without asking first.
    headers = {"content-type": content_type} if content_type else {}

    response = client.post("/api/members", content='{"name": "Mallory"}', headers=headers)

    assert response.status_code == 422
    assert client.get("/api/members").json() == []
