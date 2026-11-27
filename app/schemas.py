"""Pydantic models: the shape of data the REST API accepts and returns."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

CategoryName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class CategoryCreate(BaseModel):
    name: CategoryName


class CategoryUpdate(BaseModel):
    name: CategoryName


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ExpenseWrite(BaseModel):
    """Fields a client sends to create or replace an expense."""

    amount: Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
    ]
    spent_on: date
    # Pydantic checks the shape; the route checks that the category exists,
    # because that needs the request's database session.
    category_id: Annotated[int, Field(gt=0)]


class ExpenseCreate(ExpenseWrite):
    pass


class ExpenseUpdate(ExpenseWrite):
    pass


class ExpenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    description: str
    spent_on: date
    category: CategoryRead


class CategorySpend(BaseModel):
    name: str
    total: float
    percentage: float


class SummaryRead(BaseModel):
    month: str
    total: float
    categories: list[CategorySpend]
