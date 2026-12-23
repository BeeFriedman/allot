import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from allot.db import connect, migrate
from allot.main import create_app


@pytest.fixture(autouse=True)
def database_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point every test at a temporary file, so none can touch a real budget."""
    path = tmp_path / "test.db"
    monkeypatch.setenv("ALLOT_DB", str(path))
    return path


@pytest.fixture
def conn(database_file: Path) -> Iterator[sqlite3.Connection]:
    """A fully migrated, empty database that is deleted after the test."""
    connection = connect(database_file)
    migrate(connection)
    yield connection
    connection.close()


@pytest.fixture
def client() -> Iterator[TestClient]:
    """The running app with an empty database."""
    with TestClient(create_app(), base_url="http://127.0.0.1") as test_client:
        yield test_client
