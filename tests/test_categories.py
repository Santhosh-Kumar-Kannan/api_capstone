from app.models import Category


def add_categories(db, *names):
    categories = [Category(name=name) for name in names]
    db.add_all(categories)
    db.commit()
    return categories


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
