from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from allot.crud import Resource, build_router
from allot.main import create_app
from allot.models import Body

# A complete body for each endpoint, and a changed version for PUT. The rows they link to
# are created by `household`, which gives each of them id 1.
BODIES: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "members": ({"name": "Sam Example", "is_archived": False}, {"is_archived": True}),
    "accounts": (
        {
            "name": "Grocery card",
            "kind": "prepaid_debit",
            "member_id": 1,
            "is_archived": False,
        },
        {"name": "Food card", "member_id": None},
    ),
    "income-sources": (
        {
            "name": "Day job",
            "member_id": 1,
            "account_id": 1,
            "amount_cents": 185_000,
            "interval_count": 2,
            "interval_unit": "week",
            "start_date": "2027-01-08",
            "end_date": None,
        },
        {"end_date": "2027-06-30"},
    ),
    "categories": (
        {"name": "Groceries", "kind": "discretionary", "is_archived": False},
        {"name": "Food"},
    ),
    "expenses": (
        {
            "name": "Rent",
            "category_id": 1,
            "account_id": 1,
            "amount_cents": 150_000,
            "interval_count": 1,
            "interval_unit": "month",
            "start_date": "2027-01-01",
            "end_date": None,
        },
        {"amount_cents": 155_000},
    ),
    "budget-months": ({"month": "2027-02", "note": ""}, {"note": "Short month"}),
    "extra-income": (
        {
            "budget_month_id": 1,
            "description": "Tax refund",
            "amount_cents": 42_050,
            "received_on": "2027-01-31",
            "member_id": 1,
            "account_id": None,
        },
        {"amount_cents": 42_000},
    ),
    "expense-overrides": (
        {"expense_id": 1, "budget_month_id": 1, "amount_cents": 90_000, "note": "Party"},
        {"amount_cents": 0},
    ),
    "income-overrides": (
        {
            "income_source_id": 1,
            "pay_date": "2027-01-22",
            "amount_cents": 150_000,
            "note": "Two unpaid days off",
        },
        {"pay_date": "2027-02-05"},
    ),
}

LINKS = [
    ("accounts", "member_id"),
    ("income-sources", "member_id"),
    ("income-sources", "account_id"),
    ("expenses", "category_id"),
    ("expenses", "account_id"),
    ("extra-income", "budget_month_id"),
    ("extra-income", "member_id"),
    ("extra-income", "account_id"),
    ("expense-overrides", "expense_id"),
    ("expense-overrides", "budget_month_id"),
    ("income-overrides", "income_source_id"),
]


def body(path: str, **changes: Any) -> dict[str, Any]:
    return BODIES[path][0] | changes


def create(client: TestClient, path: str, **changes: Any) -> dict[str, Any]:
    response = client.post(f"/api/{path}", json=body(path, **changes))
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def household(client: TestClient) -> TestClient:
    create(client, "members", name="Alex Example")
    create(client, "accounts", name="Joint checking", kind="checking", member_id=None)
    create(client, "categories", name="Housing", kind="fixed")
    create(client, "budget-months", month="2027-01")
    create(client, "expenses", name="Insurance")
    create(client, "income-sources", name="Weekend job")
    return client


@pytest.mark.parametrize("path", BODIES)
def test_create_read_replace_delete(household: TestClient, path: str) -> None:
    original, changes = BODIES[path]

    created = create(household, path)
    url = f"/api/{path}/{created['id']}"
    assert created == original | {"id": created["id"]}
    assert household.get(url).json() == created
    assert created in household.get(f"/api/{path}").json()

    replaced = household.put(url, json=original | changes)
    assert replaced.status_code == 200, replaced.text
    assert replaced.json() == created | changes
    assert household.get(url).json() == created | changes

    assert household.delete(url).status_code == 204
    assert household.get(url).status_code == 404


@pytest.mark.parametrize(("path", "field"), [(p, f) for p in BODIES for f in BODIES[p][0]])
def test_put_needs_every_field(household: TestClient, path: str, field: str) -> None:
    created = create(household, path)
    url = f"/api/{path}/{created['id']}"
    incomplete = {key: value for key, value in body(path).items() if key != field}

    response = household.put(url, json=incomplete)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    assert household.get(url).json() == created


def test_only_an_explicit_null_clears_a_field(household: TestClient) -> None:
    source = create(household, "income-sources", end_date="2027-06-30")

    response = household.put(
        f"/api/income-sources/{source['id']}", json=body("income-sources", end_date=None)
    )

    assert response.json()["end_date"] is None


def test_post_can_leave_out_optional_fields(client: TestClient) -> None:
    response = client.post("/api/accounts", json={"name": "Savings", "kind": "savings"})

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "Savings",
        "kind": "savings",
        "member_id": None,
        "is_archived": False,
    }


def test_rules_only_the_database_knows_are_422(database_file: Path) -> None:
    # A model that forgot names can't be blank, so only the table's CHECK catches it.
    class LooseMemberIn(Body):
        name: str

    class LooseMember(LooseMemberIn):
        id: int
        is_archived: bool

    app = create_app()
    app.include_router(
        build_router(Resource("loose", "members", "member", LooseMemberIn, LooseMember))
    )
    with TestClient(app, base_url="http://127.0.0.1") as client:
        client.post("/api/loose", json={"name": "Sam Example"})

        for response in [
            client.post("/api/loose", json={"name": ""}),
            client.put("/api/loose/1", json={"name": ""}),
        ]:
            assert response.status_code == 422
            assert response.json()["detail"].startswith("The database rejected this member: CHECK")
        assert [row["name"] for row in client.get("/api/loose").json()] == ["Sam Example"]


@pytest.mark.parametrize("path", BODIES)
def test_missing_row_is_404(household: TestClient, path: str) -> None:
    url = f"/api/{path}/999"

    assert household.get(url).status_code == 404
    assert household.put(url, json=body(path)).status_code == 404
    assert household.delete(url).status_code == 404


@pytest.mark.parametrize("row_id", ["0", "-1", "abc", str(2**63)])
def test_impossible_id_is_422(client: TestClient, row_id: str) -> None:
    assert client.get(f"/api/members/{row_id}").status_code == 422


@pytest.mark.parametrize("path", BODIES)
def test_unknown_fields_are_rejected(household: TestClient, path: str) -> None:
    response = household.post(f"/api/{path}", json=body(path, colour="blue"))

    assert response.status_code == 422


@pytest.mark.parametrize(
    "path",
    ["income-sources", "expenses", "extra-income", "expense-overrides", "income-overrides"],
)
@pytest.mark.parametrize("amount", [10.5, 10.0, "10", True, None, -1, 10**30])
def test_money_must_be_whole_cents(household: TestClient, path: str, amount: Any) -> None:
    response = household.post(f"/api/{path}", json=body(path, amount_cents=amount))

    assert response.status_code == 422


@pytest.mark.parametrize("path", ["income-sources", "expenses", "extra-income"])
def test_zero_is_only_for_overrides(household: TestClient, path: str) -> None:
    assert household.post(f"/api/{path}", json=body(path, amount_cents=0)).status_code == 422


@pytest.mark.parametrize("number", ["NaN", "Infinity", "1e999"])
def test_numbers_json_cannot_represent_are_422(household: TestClient, number: str) -> None:
    content = f'{{"budget_month_id": 1, "expense_id": 1, "amount_cents": {number}}}'

    response = household.post(
        "/api/expense-overrides", content=content, headers={"content-type": "application/json"}
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("path", "changes"),
    [
        ("members", {"name": "   "}),
        ("members", {"name": None}),
        ("accounts", {"kind": "credit_card"}),
        ("categories", {"kind": "other"}),
        ("income-sources", {"interval_count": 0}),
        ("income-sources", {"interval_unit": "day"}),
        ("income-sources", {"start_date": "2027-02-30"}),
        ("income-sources", {"start_date": "2027-01-08T00:00:00"}),
        ("income-sources", {"start_date": 1_800_000_000}),
        ("income-sources", {"end_date": "2027-01-07"}),
        ("expenses", {"end_date": "2026-12-31"}),
        ("budget-months", {"month": "2027-13"}),
        ("budget-months", {"month": "2027-1"}),
        ("budget-months", {"month": "2027-02-01"}),
        ("extra-income", {"received_on": "01/31/2027"}),
    ],
)
def test_invalid_values_are_rejected_on_create_and_replace(
    household: TestClient, path: str, changes: dict[str, Any]
) -> None:
    assert household.post(f"/api/{path}", json=body(path, **changes)).status_code == 422

    created = create(household, path)
    url = f"/api/{path}/{created['id']}"
    assert household.put(url, json=body(path, **changes)).status_code == 422
    assert household.get(url).json() == created


@pytest.mark.parametrize(("path", "column"), LINKS)
def test_links_must_exist(household: TestClient, path: str, column: str) -> None:
    response = household.post(f"/api/{path}", json=body(path, **{column: 999}))

    assert response.status_code == 422
    assert response.json()["detail"] == f"{column} 999 does not exist"


def test_names_are_trimmed(client: TestClient) -> None:
    assert create(client, "members", name="  Sam Example ")["name"] == "Sam Example"


@pytest.mark.parametrize(
    ("path", "duplicate"),
    [
        ("members", {"name": "SAM EXAMPLE"}),
        ("accounts", {"name": "grocery card"}),
        ("categories", {"name": "groceries"}),
        ("budget-months", {}),
        ("expense-overrides", {}),
        ("income-overrides", {}),
    ],
)
def test_duplicates_are_409(household: TestClient, path: str, duplicate: dict[str, Any]) -> None:
    create(household, path)

    response = household.post(f"/api/{path}", json=body(path, **duplicate))

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


def test_renaming_to_a_taken_name_is_409(household: TestClient) -> None:
    sam = create(household, "members")

    response = household.put(f"/api/members/{sam['id']}", json=body("members", name="Alex Example"))

    assert response.status_code == 409


@pytest.mark.parametrize(
    "path", ["members", "accounts", "categories", "budget-months", "expenses", "income-sources"]
)
def test_rows_in_use_cannot_be_deleted(household: TestClient, path: str) -> None:
    create(household, "expense-overrides")
    create(household, "income-overrides")

    response = household.delete(f"/api/{path}/1")

    assert response.status_code == 409
    assert "in use" in response.json()["detail"]
    assert household.get(f"/api/{path}/1").status_code == 200
