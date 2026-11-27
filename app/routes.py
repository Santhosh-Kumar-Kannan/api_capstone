"""REST endpoints."""

import calendar
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Category, Expense
from app.schemas import (
    CategoryCreate,
    CategoryRead,
    CategoryUpdate,
    ExpenseCreate,
    ExpenseRead,
    ExpenseUpdate,
    SummaryRead,
)

router = APIRouter()

NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"description": "Category not found"}}
EXPENSE_NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"description": "Expense not found"}}
NAME_TAKEN = {status.HTTP_409_CONFLICT: {"description": "Category name already exists"}}


def get_category_or_404(category_id: int, db: Session) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category {category_id} not found",
        )
    return category


def get_expense_or_404(expense_id: int, db: Session) -> Expense:
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expense {expense_id} not found",
        )
    return expense


def validation_error(loc: list[str], msg: str, value: object) -> HTTPException:
    """A 422 in the same shape FastAPI uses for its own validation errors."""
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=[{"type": "value_error", "loc": loc, "msg": msg, "input": value}],
    )


def require_existing_category(category_id: int, db: Session) -> None:
    if db.get(Category, category_id) is None:
        raise validation_error(
            ["body", "category_id"], f"Category {category_id} does not exist", category_id
        )


def commit_or_name_conflict(db: Session, name: str) -> None:
    """Commit, turning a violation of the unique name constraint into a 409."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Category named '{name}' already exists",
        )


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.id)).all()


@router.post(
    "/categories",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    responses=NAME_TAKEN,
)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)):
    category = Category(name=payload.name)
    db.add(category)
    commit_or_name_conflict(db, payload.name)
    return category


@router.get("/categories/{category_id}", response_model=CategoryRead, responses=NOT_FOUND)
def get_category(category_id: int, db: Session = Depends(get_db)):
    return get_category_or_404(category_id, db)


@router.put(
    "/categories/{category_id}",
    response_model=CategoryRead,
    responses={**NOT_FOUND, **NAME_TAKEN},
)
def update_category(
    category_id: int, payload: CategoryUpdate, db: Session = Depends(get_db)
):
    category = get_category_or_404(category_id, db)
    category.name = payload.name
    commit_or_name_conflict(db, payload.name)
    return category


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        **NOT_FOUND,
        status.HTTP_409_CONFLICT: {"description": "Category still has expenses"},
    },
)
def delete_category(category_id: int, db: Session = Depends(get_db)) -> None:
    category = get_category_or_404(category_id, db)
    has_expenses = db.scalars(
        select(Expense.id).where(Expense.category_id == category_id).limit(1)
    ).first()
    if has_expenses is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Category {category_id} still has expenses and cannot be deleted",
        )
    db.delete(category)
    db.commit()


@router.get("/expenses", response_model=list[ExpenseRead])
def list_expenses(
    category_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    db: Session = Depends(get_db),
):
    """List expenses, oldest first. All filters are optional and combine with AND."""
    if from_date is not None and to_date is not None and from_date > to_date:
        raise validation_error(
            ["query", "to_date"], "to_date must not be before from_date", to_date.isoformat()
        )

    query = select(Expense).options(selectinload(Expense.category))
    if category_id is not None:
        query = query.where(Expense.category_id == category_id)
    if from_date is not None:
        query = query.where(Expense.spent_on >= from_date)
    if to_date is not None:
        query = query.where(Expense.spent_on <= to_date)
    return db.scalars(query.order_by(Expense.spent_on, Expense.id)).all()


@router.post(
    "/expenses", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED
)
def create_expense(payload: ExpenseCreate, db: Session = Depends(get_db)):
    require_existing_category(payload.category_id, db)
    expense = Expense(**payload.model_dump())
    db.add(expense)
    db.commit()
    return expense


@router.get(
    "/expenses/{expense_id}", response_model=ExpenseRead, responses=EXPENSE_NOT_FOUND
)
def get_expense(expense_id: int, db: Session = Depends(get_db)):
    return get_expense_or_404(expense_id, db)


@router.put(
    "/expenses/{expense_id}", response_model=ExpenseRead, responses=EXPENSE_NOT_FOUND
)
def update_expense(
    expense_id: int, payload: ExpenseUpdate, db: Session = Depends(get_db)
):
    expense = get_expense_or_404(expense_id, db)
    require_existing_category(payload.category_id, db)
    for field, value in payload.model_dump().items():
        setattr(expense, field, value)
    db.commit()
    db.refresh(expense)
    return expense


@router.delete(
    "/expenses/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=EXPENSE_NOT_FOUND,
)
def delete_expense(expense_id: int, db: Session = Depends(get_db)) -> None:
    expense = get_expense_or_404(expense_id, db)
    db.delete(expense)
    db.commit()


@router.get("/summary", response_model=SummaryRead)
def get_summary(
    month: str = Query(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Month to summarise, as YYYY-MM",
        examples=["2026-11"],
    ),
    db: Session = Depends(get_db),
):
    """Total spend for one month, broken down by category (largest first)."""
    year, month_number = (int(part) for part in month.split("-"))
    try:
        first_day = date(year, month_number, 1)
    except ValueError:  # year 0000 passes the pattern but is not a real date
        raise validation_error(["query", "month"], "month is not a valid YYYY-MM", month)
    last_day = date(year, month_number, calendar.monthrange(year, month_number)[1])

    category_total = func.sum(Expense.amount)
    rows = db.execute(
        select(Category.name, category_total)
        .join(Expense.category)
        .where(Expense.spent_on >= first_day, Expense.spent_on <= last_day)
        .group_by(Category.id)
        .order_by(category_total.desc(), Category.name)
    ).all()

    cents = Decimal("0.01")
    totals = [(name, Decimal(total).quantize(cents)) for name, total in rows]
    month_total = sum((total for _, total in totals), Decimal("0"))
    return {
        "month": month,
        "total": month_total,
        "categories": [
            {
                "name": name,
                "total": total,
                "percentage": round(total / month_total * 100, 2),
            }
            for name, total in totals
        ],
    }
