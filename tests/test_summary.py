from datetime import date
from decimal import Decimal

import pytest

from app.models import Category, Expense


@pytest.fixture
def spending(db):
    """October: Food 30. November: Rent 600, Food 300 (two expenses), Fun 100."""
    rent, food, fun, unused = (Category(name=n) for n in ("Rent", "Food", "Fun", "Unused"))
    db.add_all([rent, food, fun, unused])
    rows = [
        (food, "30.00", date(2026, 10, 31)),
        (rent, "600.00", date(2026, 11, 1)),
        (food, "120.50", date(2026, 11, 2)),
        (food, "179.50", date(2026, 11, 30)),
        (fun, "100.00", date(2026, 11, 15)),
        (fun, "45.00", date(2026, 12, 1)),
    ]
    db.add_all(
        Expense(category=c, amount=Decimal(a), description="x", spent_on=d)
        for c, a, d in rows
    )
    db.commit()


def test_summary_returns_total_and_breakdown_largest_first(client, spending):
    response = client.get("/summary", params={"month": "2026-11"})

    assert response.status_code == 200
    assert response.json() == {
        "month": "2026-11",
        "total": 1000.0,
        "categories": [
            {"name": "Rent", "total": 600.0, "percentage": 60.0},
            {"name": "Food", "total": 300.0, "percentage": 30.0},
            {"name": "Fun", "total": 100.0, "percentage": 10.0},
        ],
    }


def test_summary_only_counts_expenses_inside_the_month(client, spending):
    october = client.get("/summary", params={"month": "2026-10"}).json()

    assert october["total"] == 30.0
    assert october["categories"] == [{"name": "Food", "total": 30.0, "percentage": 100.0}]


def test_summary_for_month_without_expenses_is_zero_and_empty(client, spending):
    response = client.get("/summary", params={"month": "2025-01"})

    assert response.status_code == 200
    assert response.json() == {"month": "2025-01", "total": 0.0, "categories": []}


def test_summary_returns_422_for_invalid_month(client):
    response = client.get("/summary", params={"month": "2026-13"})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "month"]
