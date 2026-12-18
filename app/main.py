import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.config import Settings, get_settings
from app.db import Base, make_engine
from app.deps import DbSession
from app.ratelimit import RateLimiter, default_rate_limit
from app.routers import auth, expenses

logger = logging.getLogger("expense_tracker")

DESCRIPTION = """
REST API for the Expense Tracker Flutter app.

1. **POST /auth/register** to create an account.
2. Click **Authorize** (top right), enter your email as *username* and your password.
3. Try the **/expenses** endpoints below.
"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        Base.metadata.create_all(engine)
        yield
        engine.dispose()

    app = FastAPI(
        title="Expense Tracker API",
        description=DESCRIPTION,
        version="1.0.0",
        lifespan=lifespan,
        dependencies=[Depends(default_rate_limit)],
    )
    app.state.settings = settings
    app.state.session_factory = sessionmaker(engine, expire_on_commit=False)
    app.state.rate_limiter = RateLimiter(
        enabled=settings.rate_limit_enabled,
        default=settings.rate_limit_default,
        auth=settings.rate_limit_auth,
        trust_cloudflare_headers=settings.trust_cloudflare_headers,
    )

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )

    app.include_router(auth.router)
    app.include_router(expenses.router)

    @app.get("/health", tags=["Health"], summary="Is the server (and database) up?")
    def health(db: DbSession) -> dict[str, str]:
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError:
            logger.exception("Health check failed")
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "Database unavailable"
            ) from None
        return {"status": "ok"}

    return app
