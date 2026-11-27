from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models import Category, Expense


def add_categories(db, *names):
    categories = [Category(name=name) for name in names]
    db.add_all(categories)
    db.commit()
    return categories


# GET /categories and GET /categories/{id}


def test_list_categories_returns_all_in_id_order(client, db):
    add_categories(db, "Rent", "Food", "Fun")

    response = client.get("/categories")

    assert response.status_code == 200
    assert response.json() == [
        {"id": 1, "name": "Rent"},
        {"id": 2, "name": "Food"},
        {"id": 3, "name": "Fun"},
    ]


def test_list_categories_is_empty_when_there_are_none(client):
    response = client.get("/categories")

    assert response.status_code == 200
    assert response.json() == []


def test_get_category_returns_the_category(client, db):
    _, food = add_categories(db, "Rent", "Food")

    response = client.get(f"/categories/{food.id}")

    assert response.status_code == 200
    assert response.json() == {"id": food.id, "name": "Food"}


def test_get_category_returns_404_for_unknown_id(client, db):
    add_categories(db, "Rent")

    response = client.get("/categories/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Category 999 not found"}


def test_get_category_returns_422_for_non_integer_id(client):
    response = client.get("/categories/abc")

    assert response.status_code == 422


# POST /categories


def test_create_category_returns_201_and_saves_it(client, db):
    response = client.post("/categories", json={"name": "Health"})

    assert response.status_code == 201
    assert response.json() == {"id": 1, "name": "Health"}
    assert db.get(Category, 1).name == "Health"


def test_create_category_strips_surrounding_whitespace(client):
    response = client.post("/categories", json={"name": "  Health  "})

    assert response.status_code == 201
    assert response.json()["name"] == "Health"


def test_create_category_returns_409_for_duplicate_name(client, db):
    add_categories(db, "Food")

    response = client.post("/categories", json={"name": "Food"})

    assert response.status_code == 409
    assert response.json() == {"detail": "Category named 'Food' already exists"}
    assert db.scalar(select(func.count()).select_from(Category)) == 1


@pytest.mark.parametrize(
    "payload",
    [{}, {"name": ""}, {"name": "   "}, {"name": None}, {"name": "x" * 101}],
    ids=["missing", "empty", "blank", "null", "too long"],
)
def test_create_category_returns_422_for_invalid_name(client, db, payload):
    response = client.post("/categories", json=payload)

    assert response.status_code == 422
    assert db.scalar(select(func.count()).select_from(Category)) == 0


# PUT /categories/{id}


def test_update_category_renames_it(client, db):
    (food,) = add_categories(db, "Food")

    response = client.put(f"/categories/{food.id}", json={"name": "Groceries"})

    assert response.status_code == 200
    assert response.json() == {"id": food.id, "name": "Groceries"}
    db.refresh(food)
    assert food.name == "Groceries"


def test_update_category_accepts_its_own_current_name(client, db):
    (food,) = add_categories(db, "Food")

    response = client.put(f"/categories/{food.id}", json={"name": "Food"})

    assert response.status_code == 200
    assert response.json() == {"id": food.id, "name": "Food"}


def test_update_category_returns_404_for_unknown_id(client):
    response = client.put("/categories/999", json={"name": "Groceries"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Category 999 not found"}


def test_update_category_returns_409_for_name_of_another_category(client, db):
    rent, food = add_categories(db, "Rent", "Food")

    response = client.put(f"/categories/{food.id}", json={"name": "Rent"})

    assert response.status_code == 409
    assert response.json() == {"detail": "Category named 'Rent' already exists"}
    db.refresh(food)
    assert food.name == "Food"


def test_update_category_returns_422_for_empty_name(client, db):
    (food,) = add_categories(db, "Food")

    response = client.put(f"/categories/{food.id}", json={"name": ""})

    assert response.status_code == 422
    db.refresh(food)
    assert food.name == "Food"


# DELETE /categories/{id}


def test_delete_category_returns_204_and_removes_it(client, db):
    rent, food = add_categories(db, "Rent", "Food")

    response = client.delete(f"/categories/{food.id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/categories/{food.id}").status_code == 404
    assert client.get(f"/categories/{rent.id}").status_code == 200


def test_delete_category_returns_404_for_unknown_id(client):
    response = client.delete("/categories/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Category 999 not found"}


def test_delete_category_returns_409_when_it_has_expenses(client, db):
    (food,) = add_categories(db, "Food")
    db.add(
        Expense(
            category=food,
            amount=Decimal("12.50"),
            description="Lunch",
            spent_on=date(2026, 11, 27),
        )
    )
    db.commit()

    response = client.delete(f"/categories/{food.id}")

    assert response.status_code == 409
    assert response.json() == {
        "detail": f"Category {food.id} still has expenses and cannot be deleted"
    }
    assert client.get(f"/categories/{food.id}").status_code == 200
