import math
import time

from fastapi import HTTPException, Request, status
from limits import RateLimitItem, parse
from limits.storage import MemoryStorage
from limits.strategies import FixedWindowRateLimiter


class RateLimiter:
    """Small in-memory rate limiter. Run a single worker process (see README)."""

    def __init__(
        self, *, enabled: bool, default: str, auth: str, trust_cloudflare_headers: bool
    ) -> None:
        self._enabled = enabled
        self._trust_cloudflare_headers = trust_cloudflare_headers
        self._limits: dict[str, RateLimitItem] = {
            "default": parse(default),
            "auth": parse(auth),
        }
        self._strategy = FixedWindowRateLimiter(MemoryStorage())

    def _client_key(self, request: Request) -> str:
        if self._trust_cloudflare_headers:
            forwarded = request.headers.get("cf-connecting-ip")
            if forwarded:
                return forwarded.strip()
        return request.client.host if request.client else "unknown"

    def check(self, request: Request, scope: str) -> None:
        if not self._enabled:
            return
        limit = self._limits[scope]
        key = self._client_key(request)
        if self._strategy.hit(limit, scope, key):
            return
        reset_time = self._strategy.get_window_stats(limit, scope, key).reset_time
        retry_after = max(1, math.ceil(reset_time - time.time()))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests, please slow down",
            headers={"Retry-After": str(retry_after)},
        )


def default_rate_limit(request: Request) -> None:
    request.app.state.rate_limiter.check(request, "default")


def auth_rate_limit(request: Request) -> None:
    request.app.state.rate_limiter.check(request, "auth")
