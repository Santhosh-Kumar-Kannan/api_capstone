from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models import Category, Expense


@pytest.fixture
def categories(db):
    """Two categories: Food (id 1) and Travel (id 2)."""
    food, travel = Category(name="Food"), Category(name="Travel")
    db.add_all([food, travel])
    db.commit()
    return food, travel


@pytest.fixture
def expenses(db, categories):
    """Four expenses across two categories and two months."""
    food, travel = categories
    rows = [
        Expense(category=food, amount=Decimal("10.00"), description="Groceries", spent_on=date(2026, 10, 5)),
        Expense(category=travel, amount=Decimal("50.00"), description="Train", spent_on=date(2026, 10, 20)),
        Expense(category=food, amount=Decimal("20.50"), description="Dinner", spent_on=date(2026, 11, 3)),
        Expense(category=travel, amount=Decimal("75.25"), description="Flight", spent_on=date(2026, 11, 18)),
    ]
    db.add_all(rows)
    db.commit()
    return rows


def expense_count(db):
    return db.scalar(select(func.count()).select_from(Expense))


def valid_payload(category, **overrides):
    payload = {
        "amount": 12.5,
        "description": "Lunch",
        "spent_on": "2026-11-27",
        "category_id": category.id,
    }
    payload.update(overrides)
    return payload


def descriptions(response):
    return [expense["description"] for expense in response.json()]


# GET /expenses


def test_list_expenses_returns_all_oldest_first_with_category_name(client, expenses):
    response = client.get("/expenses")

    assert response.status_code == 200
    assert descriptions(response) == ["Groceries", "Train", "Dinner", "Flight"]
    assert response.json()[0] == {
        "id": 1,
        "amount": 10.0,
        "description": "Groceries",
        "spent_on": "2026-10-05",
        "category": {"id": 1, "name": "Food"},
    }


def test_list_expenses_filters_by_category(client, expenses, categories):
    _, travel = categories

    response = client.get("/expenses", params={"category_id": travel.id})

    assert descriptions(response) == ["Train", "Flight"]


def test_list_expenses_combines_category_and_date_range(client, expenses, categories):
    food, _ = categories

    response = client.get(
        "/expenses",
        params={"category_id": food.id, "from_date": "2026-10-10", "to_date": "2026-11-30"},
    )

    assert descriptions(response) == ["Dinner"]


def test_list_expenses_returns_422_for_invalid_date_filter(client):
    response = client.get("/expenses", params={"from_date": "not-a-date"})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "from_date"]


# GET /expenses/{id}


def test_get_expense_returns_it_with_category_name(client, expenses):
    response = client.get(f"/expenses/{expenses[3].id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": expenses[3].id,
        "amount": 75.25,
        "description": "Flight",
        "spent_on": "2026-11-18",
        "category": {"id": 2, "name": "Travel"},
    }


def test_get_expense_returns_404_for_unknown_id(client):
    response = client.get("/expenses/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Expense 999 not found"}


# POST /expenses


def test_create_expense_returns_201_and_saves_it(client, db, categories):
    food, _ = categories

    response = client.post("/expenses", json=valid_payload(food))

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "amount": 12.5,
        "description": "Lunch",
        "spent_on": "2026-11-27",
        "category": {"id": food.id, "name": "Food"},
    }
    assert db.get(Expense, 1).amount == Decimal("12.50")


def test_create_expense_returns_422_for_negative_amount(client, db, categories):
    response = client.post("/expenses", json=valid_payload(categories[0], amount=-5))

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "amount"]
    assert expense_count(db) == 0


def test_create_expense_returns_422_for_invalid_date(client, db, categories):
    response = client.post(
        "/expenses", json=valid_payload(categories[0], spent_on="2026-02-30")
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "spent_on"]
    assert expense_count(db) == 0


def test_create_expense_returns_422_for_unknown_category(client, db, categories):
    response = client.post(
        "/expenses", json=valid_payload(categories[0], category_id=999)
    )

    assert response.status_code == 422
    error = response.json()["detail"][0]
    assert error["loc"] == ["body", "category_id"]
    assert error["msg"] == "Category 999 does not exist"
    assert expense_count(db) == 0


# PUT /expenses/{id}


def test_update_expense_replaces_every_field(client, db, expenses, categories):
    _, travel = categories
    groceries = expenses[0]

    response = client.put(
        f"/expenses/{groceries.id}",
        json={
            "amount": 99.99,
            "description": "Taxi",
            "spent_on": "2026-12-01",
            "category_id": travel.id,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": groceries.id,
        "amount": 99.99,
        "description": "Taxi",
        "spent_on": "2026-12-01",
        "category": {"id": travel.id, "name": "Travel"},
    }


def test_update_expense_returns_404_for_unknown_id(client, categories):
    response = client.put("/expenses/999", json=valid_payload(categories[0]))

    assert response.status_code == 404
    assert response.json() == {"detail": "Expense 999 not found"}


def test_update_expense_returns_422_and_leaves_it_unchanged(client, db, expenses, categories):
    groceries = expenses[0]

    response = client.put(
        f"/expenses/{groceries.id}", json=valid_payload(categories[0], amount=-1)
    )

    assert response.status_code == 422
    db.refresh(groceries)
    assert groceries.amount == Decimal("10.00")


# DELETE /expenses/{id}


def test_delete_expense_returns_204_and_removes_only_that_expense(client, db, expenses):
    response = client.delete(f"/expenses/{expenses[0].id}")

    assert response.status_code == 204
    assert client.get(f"/expenses/{expenses[0].id}").status_code == 404
    assert expense_count(db) == 3


def test_delete_expense_returns_404_for_unknown_id(client):
    response = client.delete("/expenses/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Expense 999 not found"}
