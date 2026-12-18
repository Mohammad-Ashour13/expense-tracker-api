import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import Category, Expense
from app.schemas import ExpenseCreate, ExpenseOut, ExpensePayload, ExpenseUpdate

router = APIRouter(prefix="/expenses", tags=["Expenses"])

NOT_FOUND = {404: {"description": "Expense not found"}}
DEFAULT_PAGE_SIZE = 200
MAX_PAGE_SIZE = 500


def _get_owned_expense(db: DbSession, user_id: uuid.UUID, expense_id: uuid.UUID) -> Expense:
    """Fetch one of the user's expenses. Other users' expenses look like 404."""
    expense = db.scalar(
        select(Expense).where(Expense.id == expense_id, Expense.user_id == user_id)
    )
    if expense is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Expense not found")
    return expense


def _apply_payload(expense: Expense, payload: ExpensePayload) -> None:
    expense.title = payload.title
    expense.amount = Decimal(str(payload.amount))
    expense.date = payload.date
    expense.category = payload.category


@router.get("", response_model=list[ExpenseOut], summary="List my expenses")
def list_expenses(
    current_user: CurrentUser,
    db: DbSession,
    category: Category | None = None,
    date_from: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    date_to: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Expense]:
    """Newest first. Only your own expenses are returned."""
    query = select(Expense).where(Expense.user_id == current_user.id)
    if category is not None:
        query = query.where(Expense.category == category)
    if date_from is not None:
        query = query.where(Expense.date >= date_from)
    if date_to is not None:
        query = query.where(Expense.date <= date_to)
    query = (
        query.order_by(Expense.date.desc(), Expense.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(query))


@router.post(
    "",
    response_model=ExpenseOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add an expense",
)
def create_expense(payload: ExpenseCreate, current_user: CurrentUser, db: DbSession) -> Expense:
    """The server generates the `id`; send title, amount, date and category."""
    expense = Expense(user_id=current_user.id)
    _apply_payload(expense, payload)
    db.add(expense)
    db.commit()
    return expense


@router.get(
    "/{expense_id}",
    response_model=ExpenseOut,
    summary="Get one expense",
    responses=NOT_FOUND,
)
def get_expense(expense_id: uuid.UUID, current_user: CurrentUser, db: DbSession) -> Expense:
    return _get_owned_expense(db, current_user.id, expense_id)


@router.put(
    "/{expense_id}",
    response_model=ExpenseOut,
    summary="Replace an expense",
    responses=NOT_FOUND,
)
def update_expense(
    expense_id: uuid.UUID,
    payload: ExpenseUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> Expense:
    """Send all four fields; they replace the stored values."""
    expense = _get_owned_expense(db, current_user.id, expense_id)
    _apply_payload(expense, payload)
    db.commit()
    return expense


@router.delete(
    "/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an expense",
    responses=NOT_FOUND,
)
def delete_expense(expense_id: uuid.UUID, current_user: CurrentUser, db: DbSession) -> Response:
    expense = _get_owned_expense(db, current_user.id, expense_id)
    db.delete(expense)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
