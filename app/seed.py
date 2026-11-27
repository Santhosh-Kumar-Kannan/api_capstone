"""Seed the database: `python -m app.seed`."""

from app.database import SessionLocal
from app.main import create_tables


def seed() -> None:
    create_tables()
    with SessionLocal() as db:
        # Add seed rows here, e.g. db.add_all([...])
        db.commit()


if __name__ == "__main__":
    seed()
    print("Database seeded.")
