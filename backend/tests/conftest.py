import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from allot.db import connect, migrate


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    """A fully migrated, empty database that is deleted after the test."""
    connection = connect(tmp_path / "test.db")
    migrate(connection)
    yield connection
    connection.close()
