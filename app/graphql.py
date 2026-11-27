"""GraphQL schema (Strawberry), mounted at /graphql."""

from datetime import date

import strawberry
from fastapi import Depends
from sqlalchemy.orm import Session
from strawberry.fastapi import GraphQLRouter
from strawberry.types import Info

from app import models
from app.database import get_db
from app.queries import select_categories, select_expenses


@strawberry.type(name="Category")
class CategoryType:
    id: int
    name: str
    model: strawberry.Private[models.Category]

    @strawberry.field(description="This category's expenses, oldest first.")
    def expenses(self) -> list["ExpenseType"]:
        ordered = sorted(self.model.expenses, key=lambda e: (e.spent_on, e.id))
        return [ExpenseType.from_model(expense) for expense in ordered]

    @classmethod
    def from_model(cls, category: models.Category) -> "CategoryType":
        return cls(id=category.id, name=category.name, model=category)


@strawberry.type(name="Expense")
class ExpenseType:
    id: int
    amount: float
    description: str
    spent_on: date
    model: strawberry.Private[models.Expense]

    @strawberry.field(description="The category this expense belongs to.")
    def category(self) -> CategoryType:
        return CategoryType.from_model(self.model.category)

    @classmethod
    def from_model(cls, expense: models.Expense) -> "ExpenseType":
        return cls(
            id=expense.id,
            amount=float(expense.amount),
            description=expense.description,
            spent_on=expense.spent_on,
            model=expense,
        )


@strawberry.type
class Query:
    @strawberry.field
    def health(self) -> str:
        return "ok"

    @strawberry.field(
        description="Expenses, oldest first. Filters are optional and combine with AND."
    )
    def expenses(
        self,
        info: Info,
        category_id: int | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> list[ExpenseType]:
        if from_date is not None and to_date is not None and from_date > to_date:
            raise ValueError("toDate must not be before fromDate")
        db: Session = info.context["db"]
        rows = db.scalars(select_expenses(category_id, from_date, to_date))
        return [ExpenseType.from_model(expense) for expense in rows]

    @strawberry.field(description="All categories, each with its expenses.")
    def categories(self, info: Info) -> list[CategoryType]:
        db: Session = info.context["db"]
        return [CategoryType.from_model(c) for c in db.scalars(select_categories())]


def get_context(db: Session = Depends(get_db)) -> dict[str, Session]:
    """Give resolvers the same per-request session the REST routes use."""
    return {"db": db}


schema = strawberry.Schema(query=Query)
graphql_router = GraphQLRouter(schema, context_getter=get_context)
