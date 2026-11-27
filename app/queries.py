"""Database queries shared by the REST routes and the GraphQL resolvers."""

from datetime import date

from sqlalchemy import Select, select
from sqlalchemy.orm import selectinload

from app.models import Category, Expense


def select_expenses(
    category_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> Select[tuple[Expense]]:
    """Expenses oldest first. Every filter is optional; they combine with AND."""
    query = select(Expense).options(selectinload(Expense.category))
    if category_id is not None:
        query = query.where(Expense.category_id == category_id)
    if from_date is not None:
        query = query.where(Expense.spent_on >= from_date)
    if to_date is not None:
        query = query.where(Expense.spent_on <= to_date)
    return query.order_by(Expense.spent_on, Expense.id)


def select_categories() -> Select[tuple[Category]]:
    """Categories by id, with their expenses loaded in the same round trip."""
    return (
        select(Category).options(selectinload(Category.expenses)).order_by(Category.id)
    )
