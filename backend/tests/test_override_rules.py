"""The rules in docs/data-model.md under "Rules the API must enforce"."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

EXPENSE = {
    "name": "Groceries",
    "category_id": 1,
    "account_id": None,
    "amount_cents": 20_000,
    "interval_count": 1,
    "interval_unit": "week",
    "start_date": "2027-01-04",
    "end_date": "2027-03-29",
}
INCOME = {
    "name": "Day job",
    "member_id": 1,
    "account_id": None,
    "amount_cents": 185_000,
    "interval_count": 2,
    "interval_unit": "week",
    "start_date": "2027-01-08",
    "end_date": None,
}


def post(client: TestClient, path: str, **body: Any) -> dict[str, Any]:
    response = client.post(f"/api/{path}", json=body)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def budget(client: TestClient) -> TestClient:
    """January to April 2027 are budget months 1 to 4. The expense ends in March."""
    post(client, "members", name="Alex Example")
    post(client, "categories", name="Food", kind="discretionary")
    for month in ["2027-01", "2027-02", "2027-03", "2027-04"]:
        post(client, "budget-months", month=month)
    post(client, "expenses", **EXPENSE)
    post(client, "income-sources", **INCOME)
    return client


def test_expense_override_is_allowed_through_the_last_month(budget: TestClient) -> None:
    post(budget, "expense-overrides", expense_id=1, budget_month_id=3, amount_cents=90_000)


def test_expense_override_after_the_expense_ended_is_rejected(budget: TestClient) -> None:
    override = {"expense_id": 1, "budget_month_id": 4, "amount_cents": 90_000, "note": ""}

    response = budget.post("/api/expense-overrides", json=override)

    assert response.status_code == 422
    assert response.json()["detail"] == "The expense does not apply in 2027-04"
    assert budget.get("/api/expense-overrides").json() == []


def test_expense_override_before_the_expense_starts_is_rejected(budget: TestClient) -> None:
    december = post(budget, "budget-months", month="2026-12")
    override = {"expense_id": 1, "budget_month_id": december["id"], "amount_cents": 1}

    assert budget.post("/api/expense-overrides", json=override).status_code == 422


def test_expense_override_cannot_be_moved_outside_the_dates(budget: TestClient) -> None:
    override = {"expense_id": 1, "budget_month_id": 3, "amount_cents": 90_000, "note": ""}
    post(budget, "expense-overrides", **override)

    response = budget.put("/api/expense-overrides/1", json=override | {"budget_month_id": 4})

    assert response.status_code == 422
    assert budget.get("/api/expense-overrides/1").json()["budget_month_id"] == 3


@pytest.mark.parametrize("pay_date", ["2027-01-15", "2027-01-23", "2026-12-25"])
def test_income_override_must_be_on_a_payday(budget: TestClient, pay_date: str) -> None:
    override = {"income_source_id": 1, "pay_date": pay_date, "amount_cents": 150_000, "note": ""}

    response = budget.post("/api/income-overrides", json=override)

    assert response.status_code == 422
    assert "not a payday" in response.json()["detail"]


def test_income_override_cannot_be_moved_off_a_payday(budget: TestClient) -> None:
    override = {
        "income_source_id": 1,
        "pay_date": "2027-01-22",
        "amount_cents": 150_000,
        "note": "",
    }
    post(budget, "income-overrides", **override)

    response = budget.put("/api/income-overrides/1", json=override | {"pay_date": "2027-01-23"})

    assert response.status_code == 422


@pytest.mark.parametrize("changes", [{"end_date": "2027-02-28"}, {"start_date": "2027-04-05"}])
def test_expense_dates_cannot_strand_an_override(
    budget: TestClient, changes: dict[str, str]
) -> None:
    post(budget, "expense-overrides", expense_id=1, budget_month_id=3, amount_cents=90_000)
    new = EXPENSE | {"end_date": None} | changes

    response = budget.put("/api/expenses/1", json=new)

    assert response.status_code == 409
    assert "2027-03" in response.json()["detail"]
    assert budget.get("/api/expenses/1").json()["end_date"] == "2027-03-29"

    budget.delete("/api/expense-overrides/1")
    assert budget.put("/api/expenses/1", json=new).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"end_date": "2027-01-21"},
        {"start_date": "2027-01-15"},
        {"interval_count": 4},
        {"interval_unit": "month"},
    ],
)
def test_income_schedule_cannot_strand_an_override(
    budget: TestClient, changes: dict[str, Any]
) -> None:
    post(
        budget, "income-overrides", income_source_id=1, pay_date="2027-01-22", amount_cents=150_000
    )

    response = budget.put("/api/income-sources/1", json=INCOME | changes)

    assert response.status_code == 409
    assert "2027-01-22" in response.json()["detail"]


def test_changes_that_keep_overrides_valid_are_allowed(budget: TestClient) -> None:
    post(budget, "expense-overrides", expense_id=1, budget_month_id=3, amount_cents=90_000)
    post(
        budget, "income-overrides", income_source_id=1, pay_date="2027-01-22", amount_cents=150_000
    )

    expense = EXPENSE | {"end_date": "2027-03-01"}
    income = INCOME | {"interval_count": 1, "end_date": "2027-01-22"}
    assert budget.put("/api/expenses/1", json=expense).status_code == 200
    assert budget.put("/api/income-sources/1", json=income).status_code == 200


def test_renaming_a_month_cannot_strand_an_override(budget: TestClient) -> None:
    post(budget, "expense-overrides", expense_id=1, budget_month_id=3, amount_cents=90_000)

    assert (
        budget.put("/api/budget-months/3", json={"month": "2027-05", "note": ""}).status_code == 409
    )
    assert budget.put("/api/budget-months/3", json={"month": "2027-03", "note": "x"}).is_success
