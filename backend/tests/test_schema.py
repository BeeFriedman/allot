import sqlite3
from typing import Any

import pytest

# A valid row for each table. The parents they point at are created by `household`.
VALID: dict[str, dict[str, Any]] = {
    "members": {"name": "Sam Example"},
    "accounts": {"name": "Grocery card", "kind": "prepaid_debit", "member_id": 1},
    "income_sources": {
        "name": "Day job",
        "member_id": 1,
        "account_id": 1,
        "amount_cents": 185_000,
        "interval_count": 2,
        "interval_unit": "week",
        "start_date": "2027-01-08",
    },
    "categories": {"name": "Groceries", "kind": "discretionary"},
    "expenses": {
        "name": "Rent",
        "category_id": 1,
        "account_id": 1,
        "amount_cents": 150_000,
        "interval_count": 1,
        "interval_unit": "month",
        "start_date": "2027-01-01",
    },
    "budget_months": {"month": "2027-02"},
    "expense_overrides": {
        "expense_id": 1,
        "budget_month_id": 1,
        "amount_cents": 90_000,
        "note": "Holiday meals",
    },
    "income_overrides": {
        "income_source_id": 1,
        "pay_date": "2027-01-22",
        "amount_cents": 150_000,
        "note": "Two unpaid days off",
    },
    "extra_income": {
        "budget_month_id": 1,
        "description": "Tax refund",
        "amount_cents": 42_050,
        "received_on": "2027-01-31",
        "member_id": 1,
        "account_id": 1,
    },
}

OVERRIDES = ["expense_overrides", "income_overrides"]


def insert(conn: sqlite3.Connection, table: str, **changes: Any) -> int:
    row = VALID[table] | changes
    columns = ", ".join(row)
    values = ", ".join(f":{column}" for column in row)
    return conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({values})", row).lastrowid


@pytest.fixture
def household(conn: sqlite3.Connection) -> sqlite3.Connection:
    insert(conn, "members", name="Alex Example")
    insert(conn, "accounts", name="Joint checking", kind="checking", member_id=None)
    insert(conn, "categories", name="Housing", kind="fixed")
    insert(conn, "budget_months", month="2027-01")
    insert(conn, "expenses", name="Groceries")
    insert(conn, "income_sources", name="Weekend job")
    return conn


@pytest.mark.parametrize("table", VALID)
def test_valid_row_round_trips(household: sqlite3.Connection, table: str) -> None:
    row_id = insert(household, table)

    saved = dict(household.execute(f"SELECT * FROM {table} WHERE id = ?", [row_id]).fetchone())
    assert saved.items() >= VALID[table].items()


@pytest.mark.parametrize("table", ["income_sources", "expenses", "extra_income"])
@pytest.mark.parametrize("amount", [10.5, "ten", None, 0, -100])
def test_money_must_be_positive_whole_cents(
    household: sqlite3.Connection, table: str, amount: Any
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert(household, table, amount_cents=amount)


@pytest.mark.parametrize(
    ("table", "column"),
    [
        ("income_sources", "start_date"),
        ("income_sources", "end_date"),
        ("expenses", "start_date"),
        ("expenses", "end_date"),
        ("extra_income", "received_on"),
        ("income_overrides", "pay_date"),
    ],
)
@pytest.mark.parametrize("value", ["2027-02-30", "2027-1-8", "01/08/2027", "2027-01-08 09:00", ""])
def test_dates_must_be_real_iso_dates(
    household: sqlite3.Connection, table: str, column: str, value: str
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert(household, table, **{column: value})


@pytest.mark.parametrize("month", ["2027-13", "2027-1", "2027", "January", "2027-01-01", None])
def test_budget_month_must_be_a_real_month(conn: sqlite3.Connection, month: str | None) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "budget_months", month=month)


@pytest.mark.parametrize(
    ("table", "changes"),
    [
        ("members", {"name": "  "}),
        ("members", {"name": "alex example"}),  # Same name, different capitals.
        ("accounts", {"name": "JOINT CHECKING"}),
        ("accounts", {"kind": "credit_card"}),
        ("accounts", {"is_archived": 2}),
        ("income_sources", {"interval_unit": "day"}),
        ("income_sources", {"interval_count": 0}),
        ("income_sources", {"end_date": "2027-01-07"}),  # Before it starts.
        ("income_sources", {"member_id": None}),
        ("categories", {"name": "HOUSING"}),
        ("categories", {"kind": "other"}),
        ("categories", {"kind": None}),
        ("expenses", {"category_id": None}),
        ("expenses", {"interval_unit": "year"}),
        ("expenses", {"interval_count": -1}),
        ("expenses", {"end_date": "2026-12-31"}),
        ("budget_months", {"month": "2027-01"}),  # Already exists.
        ("extra_income", {"description": ""}),
        ("extra_income", {"budget_month_id": None}),
    ],
)
def test_invalid_rows_are_rejected(
    household: sqlite3.Connection, table: str, changes: dict[str, Any]
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert(household, table, **changes)


@pytest.mark.parametrize(
    ("table", "column"),
    [
        ("accounts", "member_id"),
        ("income_sources", "member_id"),
        ("income_sources", "account_id"),
        ("expenses", "category_id"),
        ("expenses", "account_id"),
        ("expense_overrides", "expense_id"),
        ("expense_overrides", "budget_month_id"),
        ("income_overrides", "income_source_id"),
        ("extra_income", "budget_month_id"),
        ("extra_income", "member_id"),
        ("extra_income", "account_id"),
    ],
)
def test_links_must_point_at_existing_rows(
    household: sqlite3.Connection, table: str, column: str
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert(household, table, **{column: 999})


@pytest.mark.parametrize(
    "parent",
    ["members", "accounts", "categories", "expenses", "income_sources", "budget_months"],
)
def test_rows_in_use_cannot_be_deleted(household: sqlite3.Connection, parent: str) -> None:
    insert(household, "expense_overrides")
    insert(household, "income_overrides")
    insert(household, "extra_income")

    with pytest.raises(sqlite3.IntegrityError):
        household.execute(f"DELETE FROM {parent} WHERE id = 1")


@pytest.mark.parametrize("table", OVERRIDES)
def test_override_can_be_zero_to_skip_a_month(household: sqlite3.Connection, table: str) -> None:
    row_id = insert(household, table, amount_cents=0)

    saved = household.execute(f"SELECT * FROM {table} WHERE id = ?", [row_id]).fetchone()
    assert saved["amount_cents"] == 0


@pytest.mark.parametrize("table", OVERRIDES)
@pytest.mark.parametrize("amount", [10.5, "ten", None, -1])
def test_override_must_be_whole_cents_and_not_negative(
    household: sqlite3.Connection, table: str, amount: Any
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert(household, table, amount_cents=amount)


def test_expense_has_one_override_per_month(household: sqlite3.Connection) -> None:
    february = insert(household, "budget_months", month="2027-02")
    insert(household, "expense_overrides")
    insert(household, "expense_overrides", budget_month_id=february)

    with pytest.raises(sqlite3.IntegrityError):
        insert(household, "expense_overrides", amount_cents=1)


def test_each_paycheck_in_a_month_has_its_own_override(household: sqlite3.Connection) -> None:
    for pay_date in ["2027-01-01", "2027-01-15", "2027-01-29"]:
        insert(household, "income_overrides", pay_date=pay_date)

    with pytest.raises(sqlite3.IntegrityError):
        insert(household, "income_overrides", pay_date="2027-01-15", amount_cents=1)
