"""REST endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, Expense
from app.schemas import CategoryCreate, CategoryRead, CategoryUpdate

router = APIRouter()

NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"description": "Category not found"}}
NAME_TAKEN = {status.HTTP_409_CONFLICT: {"description": "Category name already exists"}}


def get_category_or_404(category_id: int, db: Session) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category {category_id} not found",
        )
    return category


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
