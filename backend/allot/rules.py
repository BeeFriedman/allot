"""Rules that compare rows in different tables, which the database can't check.

They are listed in docs/data-model.md. Each function runs inside the transaction that
saves ``body``, before it is written. ``row_id`` is None when creating.
"""

import sqlite3
from datetime import date

from fastapi import HTTPException

from allot.models import (
    BudgetMonthIn,
    ExpenseIn,
    ExpenseOverrideIn,
    IncomeOverrideIn,
    IncomeSourceIn,
    Schedule,
)


def _load_schedule(conn: sqlite3.Connection, table: str, row_id: int) -> Schedule:
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", [row_id]).fetchone()
    return Schedule(**{field: row[field] for field in Schedule.model_fields})


def check_expense_override(
    conn: sqlite3.Connection, row_id: int | None, body: ExpenseOverrideIn
) -> None:
    month = conn.execute(
        "SELECT month FROM budget_months WHERE id = ?", [body.budget_month_id]
    ).fetchone()["month"]
    if not _load_schedule(conn, "expenses", body.expense_id).applies_in_month(month):
        raise HTTPException(422, f"The expense does not apply in {month}")


def check_income_override(
    conn: sqlite3.Connection, row_id: int | None, body: IncomeOverrideIn
) -> None:
    if not _load_schedule(conn, "income_sources", body.income_source_id).occurs_on(body.pay_date):
        raise HTTPException(422, f"{body.pay_date} is not a payday for this income source")


def check_expense(conn: sqlite3.Connection, row_id: int | None, body: ExpenseIn) -> None:
    overrides = conn.execute(
        "SELECT month FROM expense_overrides JOIN budget_months"
        " ON budget_months.id = budget_month_id WHERE expense_id = ? ORDER BY month",
        [row_id],
    )
    stranded = [row["month"] for row in overrides if not body.applies_in_month(row["month"])]
    if stranded:
        raise HTTPException(
            409, f"The new dates leave out months with overrides: {', '.join(stranded)}"
        )


def check_income_source(conn: sqlite3.Connection, row_id: int | None, body: IncomeSourceIn) -> None:
    overrides = conn.execute(
        "SELECT pay_date FROM income_overrides WHERE income_source_id = ? ORDER BY pay_date",
        [row_id],
    )
    stranded = [
        row["pay_date"]
        for row in overrides
        if not body.occurs_on(date.fromisoformat(row["pay_date"]))
    ]
    if stranded:
        raise HTTPException(
            409, f"The new schedule leaves out paydays with overrides: {', '.join(stranded)}"
        )


def check_budget_month(conn: sqlite3.Connection, row_id: int | None, body: BudgetMonthIn) -> None:
    overrides = conn.execute(
        "SELECT expense_id FROM expense_overrides WHERE budget_month_id = ?", [row_id]
    ).fetchall()
    for row in overrides:
        if not _load_schedule(conn, "expenses", row["expense_id"]).applies_in_month(body.month):
            raise HTTPException(
                409,
                f"This month has an override for an expense not active in {body.month}",
            )
