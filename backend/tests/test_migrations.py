import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from allot import db


@pytest.fixture
def empty(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conn = db.connect(tmp_path / "empty.db")
    yield conn
    conn.close()


@pytest.fixture
def migrations(tmp_path: Path) -> Path:
    directory = tmp_path / "migrations"
    directory.mkdir()
    (directory / "0001_parent.sql").write_text(
        "CREATE TABLE parent (id INTEGER PRIMARY KEY) STRICT;"
        "CREATE TABLE child (parent_id INTEGER REFERENCES parent (id)) STRICT;"
    )
    return directory


def tables(conn: sqlite3.Connection) -> set[str]:
    return {row["name"] for row in conn.execute("SELECT name FROM sqlite_schema")}


def foreign_keys_on(conn: sqlite3.Connection) -> bool:
    return conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_real_migrations_build_the_schema(empty: sqlite3.Connection) -> None:
    version = db.migrate(empty)

    assert version == db.schema_version(empty) == len(db.load_migrations())
    assert tables(empty) >= {
        "members",
        "accounts",
        "income_sources",
        "categories",
        "expenses",
        "budget_months",
        "extra_income",
        "expense_overrides",
        "income_overrides",
    }
    assert foreign_keys_on(empty)


def test_migrating_again_keeps_data(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO members (name) VALUES ('Alex Example')")

    db.migrate(conn)

    assert conn.execute("SELECT name FROM members").fetchone()["name"] == "Alex Example"


def test_only_pending_migrations_run(empty: sqlite3.Connection, migrations: Path) -> None:
    db.migrate(empty, migrations)
    empty.execute("INSERT INTO parent (id) VALUES (1)")
    (migrations / "0002_name.sql").write_text("ALTER TABLE parent ADD COLUMN name TEXT;")

    assert db.migrate(empty, migrations) == 2
    assert dict(empty.execute("SELECT * FROM parent").fetchone()) == {"id": 1, "name": None}


def test_failed_migration_changes_nothing(empty: sqlite3.Connection, migrations: Path) -> None:
    (migrations / "0002_broken.sql").write_text("CREATE TABLE extra (id INTEGER); NOT SQL;")

    with pytest.raises(sqlite3.OperationalError):
        db.migrate(empty, migrations)

    assert db.schema_version(empty) == 0
    assert tables(empty) == set()
    assert foreign_keys_on(empty)


def test_referenced_table_can_be_rebuilt(empty: sqlite3.Connection, migrations: Path) -> None:
    db.migrate(empty, migrations)
    empty.execute("INSERT INTO parent (id) VALUES (1)")
    empty.execute("INSERT INTO child (parent_id) VALUES (1)")
    (migrations / "0002_rebuild.sql").write_text(
        "CREATE TABLE new_parent (id INTEGER PRIMARY KEY, name TEXT) STRICT;"
        "INSERT INTO new_parent (id) SELECT id FROM parent;"
        "DROP TABLE parent;"
        "ALTER TABLE new_parent RENAME TO parent;"
    )

    assert db.migrate(empty, migrations) == 2
    assert empty.execute("SELECT parent_id FROM child").fetchone()["parent_id"] == 1


def test_migration_that_orphans_rows_is_rolled_back(
    empty: sqlite3.Connection, migrations: Path
) -> None:
    db.migrate(empty, migrations)
    empty.execute("INSERT INTO parent (id) VALUES (1)")
    empty.execute("INSERT INTO child (parent_id) VALUES (1)")
    (migrations / "0002_orphan.sql").write_text("DELETE FROM parent;")

    with pytest.raises(db.MigrationError, match="missing records"):
        db.migrate(empty, migrations)

    assert db.schema_version(empty) == 1
    assert empty.execute("SELECT count(*) FROM parent").fetchone()[0] == 1


def test_newer_database_is_refused(empty: sqlite3.Connection) -> None:
    empty.execute("PRAGMA user_version = 9999")

    with pytest.raises(db.MigrationError, match="Update Allot"):
        db.migrate(empty)

    assert db.schema_version(empty) == 9999


def test_gap_in_numbering_is_refused(migrations: Path) -> None:
    (migrations / "0003_skipped_two.sql").write_text("")

    with pytest.raises(db.MigrationError, match="Expected migration 0002"):
        db.load_migrations(migrations)


def test_command_creates_database_at_configured_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "new folder" / "budget.db"
    monkeypatch.setenv("ALLOT_DB", str(path))

    db.main()

    conn = db.connect(path)
    assert db.schema_version(conn) == len(db.load_migrations())
    conn.close()


def test_default_path_is_the_ignored_data_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALLOT_DB", raising=False)
    repo_root = Path(__file__).resolve().parents[2]

    assert db.database_path() == repo_root / "data" / "allot.db"


def test_relative_path_starts_at_the_project_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALLOT_DB", "data/dev.db")

    assert db.database_path() == Path(__file__).resolve().parents[2] / "data" / "dev.db"


def backups(tmp_path: Path) -> list[Path]:
    return sorted((tmp_path / "backups").glob("*"))


def test_database_is_backed_up_before_it_changes(
    empty: sqlite3.Connection, migrations: Path, tmp_path: Path
) -> None:
    db.migrate(empty, migrations)
    empty.execute("INSERT INTO parent (id) VALUES (7)")
    (migrations / "0002_drop.sql").write_text("DROP TABLE child; DROP TABLE parent;")

    db.migrate(empty, migrations)

    [backup] = backups(tmp_path)
    assert backup.name.startswith("empty-v1-") and backup.suffix == ".db"
    copy = db.connect(backup)
    assert db.schema_version(copy) == 1
    assert copy.execute("SELECT id FROM parent").fetchone()["id"] == 7
    copy.close()


def test_no_backup_when_there_is_nothing_to_save_or_change(
    empty: sqlite3.Connection, migrations: Path, tmp_path: Path
) -> None:
    db.migrate(empty, migrations)  # Brand new.
    db.migrate(empty, migrations)  # Already up to date.

    assert backups(tmp_path) == []


def test_nothing_is_migrated_if_the_backup_fails(
    empty: sqlite3.Connection, migrations: Path, tmp_path: Path
) -> None:
    db.migrate(empty, migrations)
    (migrations / "0002_drop.sql").write_text("DROP TABLE child;")
    (tmp_path / "backups").write_text("a file where the folder should go")

    with pytest.raises(FileExistsError):
        db.migrate(empty, migrations)

    assert db.schema_version(empty) == 1
    assert "child" in tables(empty)


def test_transaction_rolls_back_on_error(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError), db.transaction(conn):
        conn.execute("INSERT INTO members (name) VALUES ('Alex Example')")
        conn.execute("INSERT INTO members (name) VALUES ('')")

    assert conn.execute("SELECT count(*) FROM members").fetchone()[0] == 0
