from datetime import date
from decimal import Decimal

import pytest

from app.models import Category, Expense


@pytest.fixture
def data(db):
    """Food (id 1) and Travel (id 2), with two expenses each."""
    food, travel = Category(name="Food"), Category(name="Travel")
    db.add_all([food, travel])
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


def test_expenses_query_filters_and_exposes_nested_category(client, data):
    body = run(
        client,
        """
        query ($categoryId: Int, $fromDate: Date, $toDate: Date) {
          expenses(categoryId: $categoryId, fromDate: $fromDate, toDate: $toDate) {
            id amount description spentOn category { id name }
          }
        }
        """,
        {"categoryId": 2, "fromDate": "2026-11-01", "toDate": "2026-11-30"},
    )

    assert "errors" not in body
    assert body["data"] == {
        "expenses": [
            {
                "id": 4,
                "amount": 75.25,
                "description": "Flight",
                "spentOn": "2026-11-18",
                "category": {"id": 2, "name": "Travel"},
            }
        ]
    }


def test_categories_query_exposes_nested_expenses(client, data):
    body = run(client, "{ categories { name expenses { description amount } } }")

    assert "errors" not in body
    assert body["data"] == {
        "categories": [
            {
                "name": "Food",
                "expenses": [
                    {"description": "Groceries", "amount": 10.0},
                    {"description": "Dinner", "amount": 20.5},
                ],
            },
            {
                "name": "Travel",
                "expenses": [
                    {"description": "Train", "amount": 50.0},
                    {"description": "Flight", "amount": 75.25},
                ],
            },
        ]
    }


def test_add_expense_mutation_returns_created_expense_with_category(client, db, data):
    body = run(
        client,
        """
        mutation ($input: AddExpenseInput!) {
          addExpense(input: $input) {
            id amount description spentOn category { id name }
          }
        }
        """,
        {"input": {"amount": 12.5, "description": "Lunch", "spentOn": "2026-11-27", "categoryId": 1}},
    )

    assert "errors" not in body
    assert body["data"] == {
        "addExpense": {
            "id": 5,
            "amount": 12.5,
            "description": "Lunch",
            "spentOn": "2026-11-27",
            "category": {"id": 1, "name": "Food"},
        }
    }
    assert db.get(Expense, 5).amount == Decimal("12.50")


def test_delete_expense_mutation_succeeds_then_errors_for_missing_id(client, db, data):
    query = "mutation ($id: Int!) { deleteExpense(id: $id) { success } }"

    deleted = run(client, query, {"id": 1})
    missing = run(client, query, {"id": 1})

    assert deleted["data"] == {"deleteExpense": {"success": True}}
    assert db.get(Expense, 1) is None
    assert missing["data"] is None
    assert missing["errors"][0]["message"] == "Expense 1 not found"
    assert missing["errors"][0]["extensions"] == {"code": "NOT_FOUND"}
