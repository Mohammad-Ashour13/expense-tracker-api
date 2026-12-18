import uuid
from datetime import date as Date
from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

from app.models import Category

MAX_AMOUNT = 1_000_000_000
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
MAX_TITLE_LENGTH = 50

Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TITLE_LENGTH),
]


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
    invite_code: str | None = Field(default=None, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ExpensePayload(BaseModel):
    """Fields the client sends when creating or replacing an expense."""

    title: Title
    amount: float = Field(gt=0, le=MAX_AMOUNT, allow_inf_nan=False)
    date: Date
    category: Category

    @field_validator("amount", mode="before")
    @classmethod
    def decimal_to_float(cls, value: object) -> object:
        # The database returns Decimal; the API always speaks plain JSON numbers.
        return float(value) if isinstance(value, Decimal) else value

    @field_validator("amount")
    @classmethod
    def round_to_cents(cls, value: float) -> float:
        rounded = round(value, 2)
        if rounded <= 0:
            raise ValueError("amount must be at least 0.01")
        return rounded


class ExpenseCreate(ExpensePayload):
    pass


class ExpenseUpdate(ExpensePayload):
    pass


class ExpenseOut(ExpensePayload):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
