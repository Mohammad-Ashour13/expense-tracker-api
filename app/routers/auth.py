import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.deps import CurrentUser, DbSession
from app.models import User
from app.ratelimit import auth_rate_limit
from app.schemas import Token, UserCreate, UserOut
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(
    prefix="/auth", tags=["Auth"], dependencies=[Depends(auth_rate_limit)]
)


def _invalid_login() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect email or password",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _invite_code_is_valid(expected: str | None, provided: str | None) -> bool:
    if expected is None:
        return True
    return secrets.compare_digest(expected.encode(), (provided or "").encode())


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new account",
    responses={
        403: {"description": "Invite code missing or wrong"},
        409: {"description": "Email already registered"},
    },
)
def register(payload: UserCreate, request: Request, db: DbSession) -> User:
    """Create an account with an email and a password (minimum 8 characters).

    If the server was started with an invite code, `invite_code` is required.
    """
    settings = request.app.state.settings
    if not _invite_code_is_valid(settings.invite_code, payload.invite_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid invite code")

    email_taken = HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise email_taken

    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise email_taken from None
    return user


@router.post(
    "/login",
    response_model=Token,
    summary="Log in and get an access token",
    responses={401: {"description": "Incorrect email or password"}},
)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    db: DbSession,
) -> Token:
    """Send `username` (your email) and `password` as **form data**, not JSON.

    Use the returned `access_token` as `Authorization: Bearer <token>`.
    """
    email = form.username.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    password_hash = user.password_hash if user else None
    if not verify_password(form.password, password_hash) or user is None:
        raise _invalid_login()

    settings = request.app.state.settings
    token = create_access_token(
        str(user.id),
        settings.secret_key,
        timedelta(minutes=settings.access_token_expire_minutes),
    )
    return Token(access_token=token)


@router.get("/me", response_model=UserOut, summary="Who am I?")
def me(current_user: CurrentUser) -> User:
    """Return the account that owns the token. Handy to check a token works."""
    return current_user
