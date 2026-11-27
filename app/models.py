"""SQLAlchemy ORM models. Define each table as a class inheriting from Base."""

from app.database import Base  # noqa: F401

# Example:
#
# from sqlalchemy import String
# from sqlalchemy.orm import Mapped, mapped_column
#
# class Item(Base):
#     __tablename__ = "items"
#
#     id: Mapped[int] = mapped_column(primary_key=True)
#     name: Mapped[str] = mapped_column(String(100))
