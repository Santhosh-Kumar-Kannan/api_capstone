"""Seed the database: `python -m app.seed`."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.database import SessionLocal
from app.main import create_tables
from app.models import Category, Expense

CATEGORIES = ["Rent", "Food", "Fun", "Travel", "Utilities"]

# (category, amount, description, spent_on)
EXPENSES = [
    ("Rent", "1200.00", "October rent", date(2026, 10, 1)),
    ("Food", "86.40", "Weekly groceries", date(2026, 10, 3)),
    ("Utilities", "64.75", "Electricity bill", date(2026, 10, 8)),
    ("Fun", "32.00", "Cinema tickets", date(2026, 10, 11)),
    ("Travel", "145.50", "Train to the coast", date(2026, 10, 17)),
    ("Food", "41.20", "Dinner with friends", date(2026, 10, 24)),
    ("Rent", "1200.00", "November rent", date(2026, 11, 1)),
    ("Utilities", "39.99", "Internet bill", date(2026, 11, 4)),
    ("Food", "92.15", "Weekly groceries", date(2026, 11, 7)),
    ("Fun", "58.00", "Concert ticket", date(2026, 11, 14)),
    ("Travel", "27.80", "Airport taxi", date(2026, 11, 19)),
    ("Utilities", "71.30", "Gas bill", date(2026, 11, 22)),
]


def seed() -> bool:
    """Insert the seed data. Returns False if the database already has data."""
    create_tables()
    with SessionLocal() as db:
        if db.scalars(select(Category).limit(1)).first() is not None:
            return False

        categories = {name: Category(name=name) for name in CATEGORIES}
        db.add_all(categories.values())
        db.add_all(
            Expense(
                category=categories[category],
                amount=Decimal(amount),
                description=description,
                spent_on=spent_on,
            )
            for category, amount, description, spent_on in EXPENSES
        )
        db.commit()
    return True


if __name__ == "__main__":
    if seed():
        print(f"Seeded {len(CATEGORIES)} categories and {len(EXPENSES)} expenses.")
    else:
        print("Database already has categories; nothing was added.")
