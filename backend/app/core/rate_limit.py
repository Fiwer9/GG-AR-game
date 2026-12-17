"""Простейший in-memory rate limiter (скользящее окно) для MVP.

Работает в пределах одного процесса. Для нескольких воркеров/инстансов
нужно заменить на Redis или ограничение на уровне reverse-proxy.
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import settings
from app.core.errors import AppError

_lock = threading.Lock()
_hits: dict[str, deque[float]] = defaultdict(deque)


def check_rate_limit(key: str, limit: int, window_seconds: int) -> None:
    if not settings.rate_limit_enabled:
        return
    now = time.monotonic()
    with _lock:
        bucket = _hits[key]
        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = int(window_seconds - (now - bucket[0])) + 1
            raise AppError(
                429,
                "TOO_MANY_REQUESTS",
                "Слишком частые запросы, попробуйте позже",
                {"retry_after_seconds": retry_after},
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
