"""Distributed rate limiting with an in-memory availability fallback."""

from __future__ import annotations

import os

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import RateLimitError
from app.infrastructure.rate_limiter import (
    FallbackRateLimitStore,
    InMemoryRateLimitStore,
    RedisRateLimitStore,
    parse_rate_limit,
)
from app.infrastructure.redis_client import get_redis_client


def _store() -> FallbackRateLimitStore:
    primary = None
    if settings.REDIS_ENABLED and settings.REDIS_URL:
        primary = RedisRateLimitStore(get_redis_client())
    return FallbackRateLimitStore(primary, InMemoryRateLimitStore())


_rate_limit_store = _store()


def _client_ip(request: Request) -> str:
    direct = request.client.host if request.client else "unknown"
    if direct in ("127.0.0.1", "::1"):
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return direct


async def _check_key(key: str, configured_limit: str) -> None:
    limit, window_seconds = parse_rate_limit(configured_limit)
    allowed = await _rate_limit_store.allow(
        key, limit=limit, window_seconds=window_seconds
    )
    if not allowed:
        raise RateLimitError(
            "Demasiados intentos. Espere antes de intentar nuevamente.", code="rate_limited"
        )


async def _check(request: Request, operation: str, configured_limit: str) -> None:
    await _check_key(f"{operation}:{_client_ip(request)}", configured_limit)


async def rate_limit_login(request: Request) -> None:
    await _check(request, "login", settings.LOGIN_RATE_LIMIT)


async def rate_limit_refresh(request: Request) -> None:
    await _check(request, "refresh", settings.REFRESH_RATE_LIMIT)


async def rate_limit_reset(request: Request) -> None:
    await _check(request, "reset", settings.RESET_RATE_LIMIT)


async def rate_limit_ai_chat(request: Request) -> None:
    """Enforce both per-IP and global rate caps on public AI demo endpoint."""
    per_ip_limit = os.getenv("AI_CHAT_RATE_LIMIT", "10/minute")
    global_limit = os.getenv("AI_CHAT_GLOBAL_RATE_LIMIT", "120/hour")
    await _check(request, "ai_chat", per_ip_limit)
    await _check_key("ai_chat:global", global_limit)
