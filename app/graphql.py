"""GraphQL schema (Strawberry), mounted at /graphql."""

from datetime import date

import strawberry
from fastapi import Depends
from graphql import GraphQLError
from pydantic import ValidationError
from sqlalchemy.orm import Session
from strawberry.fastapi import GraphQLRouter
from strawberry.types import Info
from strawberry.utils.str_converters import to_camel_case

from app import models
from app.database import get_db
from app.queries import select_categories, select_expenses
from app.schemas import ExpenseCreate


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

    @strawberry.field(description = "")
    def category_name(self) -> str:
        return CategoryType.from_model(self.model.category).name

    @classmethod
    def from_model(cls, expense: models.Expense) -> "ExpenseType":
        return cls(
            id=expense.id,
            amount=float(expense.amount),
            description=expense.description,
            spent_on=expense.spent_on,
            model=expense,
        )


@strawberry.input
class AddExpenseInput:
    amount: float
    description: str
    spent_on: date
    category_id: int


@strawberry.type
class DeleteExpenseResult:
    success: bool


def bad_input(message: str) -> GraphQLError:
    return GraphQLError(message, extensions={"code": "BAD_USER_INPUT"})


def not_found(message: str) -> GraphQLError:
    return GraphQLError(message, extensions={"code": "NOT_FOUND"})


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
            raise bad_input("toDate must not be before fromDate")
        db: Session = info.context["db"]
        rows = db.scalars(select_expenses(category_id, from_date, to_date))
        return [ExpenseType.from_model(expense) for expense in rows]

    @strawberry.field(description="All categories, each with its expenses.")
    def categories(self, info: Info) -> list[CategoryType]:
        db: Session = info.context["db"]
        return [CategoryType.from_model(c) for c in db.scalars(select_categories())]


@strawberry.type
class Mutation:
    @strawberry.mutation(description="Create an expense in an existing category.")
    def add_expense(self, info: Info, input: AddExpenseInput) -> ExpenseType:
        db: Session = info.context["db"]
        try:
            # Reuse the REST validation rules: positive amount, non-empty description.
            payload = ExpenseCreate(
                amount=input.amount,
                description=input.description,
                spent_on=input.spent_on,
                category_id=input.category_id,
            )
        except ValidationError as error:
            problems = "; ".join(
                f"{to_camel_case(str(e['loc'][0]))}: {e['msg']}" for e in error.errors()
            )
            raise bad_input(problems) from None

        if db.get(models.Category, payload.category_id) is None:
            raise bad_input(f"Category {payload.category_id} does not exist")

        expense = models.Expense(**payload.model_dump())
        db.add(expense)
        db.commit()
        return ExpenseType.from_model(expense)

    @strawberry.mutation(description="Delete an expense by id.")
    def delete_expense(self, info: Info, id: int) -> DeleteExpenseResult:
        db: Session = info.context["db"]
        expense = db.get(models.Expense, id)
        if expense is None:
            raise not_found(f"Expense {id} not found")
        db.delete(expense)
        db.commit()
        return DeleteExpenseResult(success=True)


def get_context(db: Session = Depends(get_db)) -> dict[str, Session]:
    """Give resolvers the same per-request session the REST routes use."""
    return {"db": db}


schema = strawberry.Schema(query=Query, mutation=Mutation)
graphql_router = GraphQLRouter(schema, context_getter=get_context)
