"""FastAPI dependency wiring for repository, finance service, and rate limiting."""

from collections import defaultdict, deque
from functools import lru_cache
import time
from typing import Deque, Dict

from fastapi import Depends, HTTPException, status

from app.auth import AuthenticatedUser, verify_supabase_jwt
from app.config import Settings, get_settings
from app.db.repository import FinanceRepository
from app.db.sqlite_store import SqliteStore
from app.db.supabase_store import SupabaseStore
from app.services.finance_service import FinanceService


@lru_cache
def get_repository() -> FinanceRepository:
    settings = get_settings()
    if settings.is_supabase_db_configured:
        return SupabaseStore(settings)
    return SqliteStore(settings.sqlite_db_path)


def get_finance_service(repo: FinanceRepository = Depends(get_repository)) -> FinanceService:
    return FinanceService(repo)


class SlidingWindowRateLimiter:
    """In-memory per-user sliding window rate limiter."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "code": "RATE_LIMITED",
                    "message": "Too many chat requests. Please wait a few seconds and try again.",
                },
            )
        bucket.append(now)


chat_rate_limiter = SlidingWindowRateLimiter()


def enforce_chat_rate_limit(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    chat_rate_limiter.check(user.user_id, limit=settings.chat_rate_limit_per_minute, window_seconds=60)
    return user
