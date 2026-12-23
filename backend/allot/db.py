"""SQLite connections and schema migrations.

Migrations are the numbered SQL files in ``migrations/``. The database remembers the
last one applied in ``PRAGMA user_version``. Never edit a migration that has been
released: add a new file with the next number instead.
"""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
PROJECT_DIR = Path(__file__).resolve().parents[2]


class MigrationError(Exception):
    pass


def database_path() -> Path:
    """Where the budget lives: ``$ALLOT_DB``, or ``data/allot.db``.

    A relative path starts at the project folder, whichever folder the app runs from.
    """
    return PROJECT_DIR / Path(os.environ.get("ALLOT_DB") or "data/allot.db").expanduser()


def connect(path: Path) -> sqlite3.Connection:
    """Open a database with foreign keys enforced and rows readable by column name.

    The connection is in autocommit mode: group related writes with ``transaction``.
    """
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # FastAPI may open, use and close a request's connection on different threads. That is
    # safe because it does so one step at a time and requests don't share connections.
    conn = sqlite3.connect(path, autocommit=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """Commit everything in the block, or nothing if it raises."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.execute("COMMIT")
    except BaseException:
        # SQLite has already rolled back after some errors, such as a full disk.
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def schema_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def load_migrations(directory: Path = MIGRATIONS_DIR) -> list[Path]:
    """Return migration files in order, checking they are numbered 1, 2, 3..."""
    files = sorted(directory.glob("*.sql"))
    for expected, file in enumerate(files, start=1):
        if file.name.split("_")[0] != f"{expected:04d}":
            raise MigrationError(f"Expected migration {expected:04d}, found {file.name}")
    return files


def back_up(conn: sqlite3.Connection) -> Path:
    """Copy the database into a ``backups`` folder beside it and return the copy's path."""
    source = Path(conn.execute("PRAGMA database_list").fetchone()["file"])
    folder = source.parent / "backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    name = f"{source.stem}-v{schema_version(conn)}-{datetime.now():%Y%m%d-%H%M%S-%f}"
    # Only a complete copy gets the final name.
    partial = folder / f"{name}.partial.db"
    # Read through a second connection: SQLite won't copy from one that is in a write
    # transaction, and Python would wait forever for it to finish.
    reader = sqlite3.connect(source)
    copy = sqlite3.connect(partial)
    try:
        reader.backup(copy)
    finally:
        copy.close()
        reader.close()
    return partial.rename(folder / f"{name}.db")


def migrate(conn: sqlite3.Connection, directory: Path = MIGRATIONS_DIR) -> int:
    """Apply pending migrations and return the resulting schema version.

    They all run in one transaction, so a failure leaves the database as it was. A
    database that already holds something is backed up first.
    """
    migrations = load_migrations(directory)
    # SQLite can only rebuild a referenced table with enforcement off, and the setting
    # cannot change inside a transaction. Links are checked before committing instead.
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        with transaction(conn):
            current = schema_version(conn)
            if current > len(migrations):
                raise MigrationError(
                    f"The database is at version {current}, but this copy of Allot only "
                    f"knows version {len(migrations)}. Update Allot to open it."
                )
            pending = migrations[current:]
            if pending and conn.execute("SELECT 1 FROM sqlite_schema").fetchone():
                back_up(conn)
            for file in pending:
                conn.executescript(file.read_text(encoding="utf-8"))
                if not conn.in_transaction:
                    raise MigrationError(f"{file.name} must not contain COMMIT or ROLLBACK")
            if conn.execute("PRAGMA foreign_key_check").fetchone():
                raise MigrationError("Migration left rows pointing at missing records")
            conn.execute(f"PRAGMA user_version = {len(migrations)}")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")
    return len(migrations)


def main() -> None:
    path = database_path()
    conn = connect(path)
    try:
        version = migrate(conn)
    finally:
        conn.close()
    print(f"{path} is at schema version {version}")


if __name__ == "__main__":
    main()
