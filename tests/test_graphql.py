from datetime import date
from decimal import Decimal

import pytest

from app.models import Category, Expense


@pytest.fixture
def data(db):
    """Food (id 1) and Travel (id 2) with four expenses, plus an empty Fun (id 3)."""
    food, travel, fun = (Category(name=n) for n in ("Food", "Travel", "Fun"))
    db.add_all([food, travel, fun])
    db.flush()
    rows = [
        (food, "10.00", "Groceries", date(2026, 10, 5)),
        (travel, "50.00", "Train", date(2026, 10, 20)),
        (food, "20.50", "Dinner", date(2026, 11, 3)),
        (travel, "75.25", "Flight", date(2026, 11, 18)),
    ]
    db.add_all(
        Expense(category=c, amount=Decimal(a), description=d, spent_on=s)
        for c, a, d, s in rows
    )
    db.commit()


def run(client, query, variables=None):
    response = client.post("/graphql", json={"query": query, "variables": variables})
    assert response.status_code == 200
    return response.json()


def descriptions(body):
    return [expense["description"] for expense in body["data"]["expenses"]]


FILTERED = """
query ($categoryId: Int, $fromDate: Date, $toDate: Date) {
  expenses(categoryId: $categoryId, fromDate: $fromDate, toDate: $toDate) {
    description
  }
}
"""


def test_expenses_expose_every_field_and_nested_category(client, data):
    body = run(
        client,
        "{ expenses { id amount description spentOn category { id name } } }",
    )

    assert "errors" not in body
    assert body["data"]["expenses"] == [
        {
            "id": 1,
            "amount": 10.0,
            "description": "Groceries",
            "spentOn": "2026-10-05",
            "category": {"id": 1, "name": "Food"},
        },
        {
            "id": 2,
            "amount": 50.0,
            "description": "Train",
            "spentOn": "2026-10-20",
            "category": {"id": 2, "name": "Travel"},
        },
        {
            "id": 3,
            "amount": 20.5,
            "description": "Dinner",
            "spentOn": "2026-11-03",
            "category": {"id": 1, "name": "Food"},
        },
        {
            "id": 4,
            "amount": 75.25,
            "description": "Flight",
            "spentOn": "2026-11-18",
            "category": {"id": 2, "name": "Travel"},
        },
    ]


@pytest.mark.parametrize(
    "variables, expected",
    [
        ({}, ["Groceries", "Train", "Dinner", "Flight"]),
        ({"categoryId": 2}, ["Train", "Flight"]),
        ({"fromDate": "2026-10-20"}, ["Train", "Dinner", "Flight"]),
        ({"toDate": "2026-10-20"}, ["Groceries", "Train"]),
        ({"fromDate": "2026-10-10", "toDate": "2026-11-10"}, ["Train", "Dinner"]),
        ({"categoryId": 1, "fromDate": "2026-10-10", "toDate": "2026-11-30"}, ["Dinner"]),
        ({"categoryId": 2, "toDate": "2026-10-31"}, ["Train"]),
        ({"categoryId": 999}, []),
        ({"categoryId": 3}, []),
    ],
    ids=[
        "no filters",
        "category",
        "from date inclusive",
        "to date inclusive",
        "date range",
        "all three",
        "category and to date",
        "unknown category",
        "category without expenses",
    ],
)
def test_expenses_filters(client, data, variables, expected):
    body = run(client, FILTERED, variables)

    assert "errors" not in body
    assert descriptions(body) == expected


def test_expenses_is_empty_when_there_are_none(client):
    body = run(client, "{ expenses { id } }")

    assert body == {"data": {"expenses": []}}


def test_expenses_reports_an_error_for_reversed_date_range(client, data):
    body = run(client, FILTERED, {"fromDate": "2026-11-10", "toDate": "2026-11-01"})

    assert body["data"] is None
    assert body["errors"][0]["message"] == "toDate must not be before fromDate"


def test_expenses_reports_an_error_for_invalid_date(client, data):
    body = run(client, FILTERED, {"fromDate": "2026-02-30"})

    assert body["data"] is None
    assert "fromDate" in body["errors"][0]["message"]


def test_categories_expose_nested_expenses_oldest_first(client, data):
    body = run(
        client,
        "{ categories { id name expenses { id amount description spentOn } } }",
    )

    assert "errors" not in body
    assert body["data"]["categories"] == [
        {
            "id": 1,
            "name": "Food",
            "expenses": [
                {"id": 1, "amount": 10.0, "description": "Groceries", "spentOn": "2026-10-05"},
                {"id": 3, "amount": 20.5, "description": "Dinner", "spentOn": "2026-11-03"},
            ],
        },
        {
            "id": 2,
            "name": "Travel",
            "expenses": [
                {"id": 2, "amount": 50.0, "description": "Train", "spentOn": "2026-10-20"},
                {"id": 4, "amount": 75.25, "description": "Flight", "spentOn": "2026-11-18"},
            ],
        },
        {"id": 3, "name": "Fun", "expenses": []},
    ]


def test_categories_is_empty_when_there_are_none(client):
    body = run(client, "{ categories { id } }")

    assert body == {"data": {"categories": []}}


def test_nesting_works_in_both_directions(client, data):
    body = run(
        client,
        "{ categories { name expenses { description category { name } } } }",
    )

    assert "errors" not in body
    for category in body["data"]["categories"]:
        for expense in category["expenses"]:
            assert expense["category"]["name"] == category["name"]


def test_both_queries_can_be_requested_together(client, data):
    body = run(client, "{ categories { id } expenses(categoryId: 1) { id } health }")

    assert "errors" not in body
    assert len(body["data"]["categories"]) == 3
    assert len(body["data"]["expenses"]) == 2
    assert body["data"]["health"] == "ok"


def test_schema_declares_the_expected_types_and_arguments(client):
    body = run(
        client,
        """
        {
          __type(name: "Query") {
            fields { name args { name type { name } } }
          }
        }
        """,
    )

    fields = {f["name"]: f for f in body["data"]["__type"]["fields"]}
    assert {"expenses", "categories"} <= set(fields)
    assert {a["name"]: a["type"]["name"] for a in fields["expenses"]["args"]} == {
        "categoryId": "Int",
        "fromDate": "Date",
        "toDate": "Date",
    }
