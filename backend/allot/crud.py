"""List, create, read, replace and delete endpoints, built the same way for each table."""

import sqlite3
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Request

from allot.db import connect, transaction
from allot.models import MAX_ID, Body, require_all_fields


def get_connection(request: Request) -> Iterator[sqlite3.Connection]:
    conn = connect(request.app.state.database_path)
    try:
        yield conn
    finally:
        conn.close()


Connection = Annotated[sqlite3.Connection, Depends(get_connection)]
RowId = Annotated[int, Path(ge=1, le=MAX_ID)]


@dataclass(frozen=True)
class Resource:
    path: str
    table: str
    label: str
    body: type[Body]
    result: type[Body]
    # Columns that point at another table.
    links: Mapping[str, str] = field(default_factory=dict)
    # An extra check from allot.rules, run before saving.
    check: Callable[[sqlite3.Connection, int | None, Any], None] | None = None


def build_router(resource: Resource) -> APIRouter:
    # Table and column names below come from our own code, never from a request.
    router = APIRouter(prefix=f"/api/{resource.path}", tags=[resource.path])
    table = resource.table
    replacement = require_all_fields(resource.body)

    def find(conn: sqlite3.Connection, row_id: int) -> dict[str, Any]:
        row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", [row_id]).fetchone()
        if row is None:
            raise HTTPException(404, f"No {resource.label} with id {row_id}")
        return dict(row)

    def validate(conn: sqlite3.Connection, row_id: int | None, body: Body) -> dict[str, Any]:
        values = body.model_dump(mode="json")
        for column, parent in resource.links.items():
            linked_id = values[column]
            if linked_id is None:
                continue
            if not conn.execute(f"SELECT 1 FROM {parent} WHERE id = ?", [linked_id]).fetchone():
                raise HTTPException(422, f"{column} {linked_id} does not exist")
        if resource.check:
            resource.check(conn, row_id, body)
        return values

    def save(conn: sqlite3.Connection, sql: str, values: dict[str, Any]) -> sqlite3.Cursor:
        try:
            return conn.execute(sql, values)
        except sqlite3.IntegrityError as error:
            if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                raise HTTPException(409, f"This {resource.label} already exists") from error
            # The models should catch everything else first. If the schema has a rule they
            # lack, name it: SQLite's message includes the constraint that failed.
            raise HTTPException(
                422, f"The database rejected this {resource.label}: {error}"
            ) from error

    @router.get("", response_model=list[resource.result])
    def list_all(conn: Connection) -> Any:
        return [dict(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY id")]

    @router.post("", response_model=resource.result, status_code=201)
    def create(body: resource.body, conn: Connection) -> Any:
        with transaction(conn):
            values = validate(conn, None, body)
            columns = ", ".join(values)
            placeholders = ", ".join(f":{column}" for column in values)
            sql = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
            return find(conn, save(conn, sql, values).lastrowid)

    @router.get("/{row_id}", response_model=resource.result)
    def read(row_id: RowId, conn: Connection) -> Any:
        return find(conn, row_id)

    @router.put("/{row_id}", response_model=resource.result)
    def replace(row_id: RowId, body: replacement, conn: Connection) -> Any:
        with transaction(conn):
            find(conn, row_id)
            values = validate(conn, row_id, body)
            assignments = ", ".join(f"{column} = :{column}" for column in values)
            sql = f"UPDATE {table} SET {assignments} WHERE id = :id"
            save(conn, sql, values | {"id": row_id})
            return find(conn, row_id)

    @router.delete("/{row_id}", status_code=204)
    def delete(row_id: RowId, conn: Connection) -> None:
        with transaction(conn):
            find(conn, row_id)
            try:
                conn.execute(f"DELETE FROM {table} WHERE id = ?", [row_id])
            except sqlite3.IntegrityError as error:
                raise HTTPException(
                    409, f"This {resource.label} is in use, so it can't be deleted"
                ) from error

    return router
