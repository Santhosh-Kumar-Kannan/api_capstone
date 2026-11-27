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


def add_expense(db, category, amount, description, spent_on):
    expense = Expense(
        category=category,
        amount=Decimal(amount),
        description=description,
        spent_on=spent_on,
    )
    db.add(expense)
    db.commit()
    return expense


@pytest.fixture
def expenses(db, categories):
    """Four expenses across two categories and two months."""
    food, travel = categories
    return [
        add_expense(db, food, "10.00", "Groceries", date(2026, 10, 5)),
        add_expense(db, travel, "50.00", "Train", date(2026, 10, 20)),
        add_expense(db, food, "20.50", "Dinner", date(2026, 11, 3)),
        add_expense(db, travel, "75.25", "Flight", date(2026, 11, 18)),
    ]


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


def test_list_expenses_returns_all_oldest_first_with_category(client, expenses):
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


def test_list_expenses_is_empty_when_there_are_none(client):
    response = client.get("/expenses")

    assert response.status_code == 200
    assert response.json() == []


def test_list_expenses_filters_by_category(client, expenses, categories):
    _, travel = categories

    response = client.get("/expenses", params={"category_id": travel.id})

    assert descriptions(response) == ["Train", "Flight"]
    assert {e["category"]["name"] for e in response.json()} == {"Travel"}


def test_list_expenses_filters_from_date_inclusive(client, expenses):
    response = client.get("/expenses", params={"from_date": "2026-10-20"})

    assert descriptions(response) == ["Train", "Dinner", "Flight"]


def test_list_expenses_filters_to_date_inclusive(client, expenses):
    response = client.get("/expenses", params={"to_date": "2026-10-20"})

    assert descriptions(response) == ["Groceries", "Train"]


def test_list_expenses_filters_by_date_range(client, expenses):
    response = client.get(
        "/expenses", params={"from_date": "2026-10-10", "to_date": "2026-11-10"}
    )

    assert descriptions(response) == ["Train", "Dinner"]


def test_list_expenses_combines_all_three_filters(client, expenses, categories):
    food, _ = categories

    response = client.get(
        "/expenses",
        params={
            "category_id": food.id,
            "from_date": "2026-10-10",
            "to_date": "2026-11-30",
        },
    )

    assert descriptions(response) == ["Dinner"]


def test_list_expenses_is_empty_for_unknown_category(client, expenses):
    response = client.get("/expenses", params={"category_id": 999})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "params",
    [
        {"from_date": "not-a-date"},
        {"to_date": "2026-02-30"},
        {"category_id": "abc"},
        {"from_date": "2026-11-10", "to_date": "2026-11-01"},
    ],
    ids=["bad from_date", "impossible to_date", "bad category_id", "range reversed"],
)
def test_list_expenses_returns_422_for_invalid_filters(client, expenses, params):
    response = client.get("/expenses", params=params)

    assert response.status_code == 422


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
    saved = db.get(Expense, 1)
    assert saved.amount == Decimal("12.50")
    assert saved.spent_on == date(2026, 11, 27)
    assert saved.category_id == food.id


@pytest.mark.parametrize("amount", [0, -5, "abc", None, 1.999, 123456789.12])
def test_create_expense_returns_422_for_invalid_amount(client, db, categories, amount):
    response = client.post("/expenses", json=valid_payload(categories[0], amount=amount))

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "amount"]
    assert expense_count(db) == 0


@pytest.mark.parametrize("spent_on", ["2026-02-30", "27/11/2026", "yesterday", "", None])
def test_create_expense_returns_422_for_invalid_date(client, db, categories, spent_on):
    response = client.post(
        "/expenses", json=valid_payload(categories[0], spent_on=spent_on)
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "spent_on"]
    assert expense_count(db) == 0


@pytest.mark.parametrize("description", ["", "   ", None, "x" * 256])
def test_create_expense_returns_422_for_invalid_description(
    client, db, categories, description
):
    response = client.post(
        "/expenses", json=valid_payload(categories[0], description=description)
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "description"]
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


def test_create_expense_returns_422_listing_every_missing_field(client, db):
    response = client.post("/expenses", json={})

    assert response.status_code == 422
    assert {error["loc"][1] for error in response.json()["detail"]} == {
        "amount",
        "description",
        "spent_on",
        "category_id",
    }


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
    db.refresh(groceries)
    assert groceries.amount == Decimal("99.99")
    assert groceries.category_id == travel.id


def test_update_expense_returns_404_for_unknown_id(client, categories):
    response = client.put("/expenses/999", json=valid_payload(categories[0]))

    assert response.status_code == 404
    assert response.json() == {"detail": "Expense 999 not found"}


@pytest.mark.parametrize(
    "field, value",
    [("amount", -1), ("spent_on", "2026-02-30"), ("description", ""), ("category_id", 999)],
)
def test_update_expense_returns_422_and_leaves_it_unchanged(
    client, db, expenses, categories, field, value
):
    groceries = expenses[0]

    response = client.put(
        f"/expenses/{groceries.id}", json=valid_payload(categories[0], **{field: value})
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    db.refresh(groceries)
    assert groceries.description == "Groceries"
    assert groceries.amount == Decimal("10.00")


# DELETE /expenses/{id}


def test_delete_expense_returns_204_and_removes_only_that_expense(client, db, expenses):
    response = client.delete(f"/expenses/{expenses[0].id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/expenses/{expenses[0].id}").status_code == 404
    assert expense_count(db) == 3


def test_delete_expense_returns_404_for_unknown_id(client):
    response = client.delete("/expenses/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Expense 999 not found"}


def test_category_can_be_deleted_once_its_expenses_are_gone(client, db, categories):
    food, _ = categories
    lunch = add_expense(db, food, "8.00", "Lunch", date(2026, 11, 1))

    assert client.delete(f"/categories/{food.id}").status_code == 409
    assert client.delete(f"/expenses/{lunch.id}").status_code == 204
    assert client.delete(f"/categories/{food.id}").status_code == 204
