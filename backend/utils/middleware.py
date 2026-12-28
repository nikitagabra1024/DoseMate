import logging
import os
import threading
import time
import uuid
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("dosemate.http")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attaches request IDs, logs HTTP metrics, and adds security headers."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id
        start = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.exception(
                "request_id=%s method=%s path=%s status=500 duration_ms=%s",
                request_id,
                request.method,
                request.url.path,
                duration_ms,
            )
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        if request.url.path not in ("/docs", "/openapi.json", "/redoc"):
            response.headers["Cache-Control"] = "no-store"

        logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%s",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple thread-safe sliding-window in-memory rate limiter."""

    def __init__(self, app):
        super().__init__(app)
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    async def dispatch(self, request: Request, call_next):
        enabled = os.getenv("RATE_LIMIT_ENABLED", "true").lower() not in ("false", "0", "no")
        if not enabled or request.url.path in ("/", "/health", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)

        window = max(1, int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60")))
        auth_paths = {"/auth/login", "/auth/register"}
        if request.url.path in auth_paths:
            limit = max(1, int(os.getenv("RATE_LIMIT_AUTH_REQUESTS", "20")))
            bucket_name = "auth"
        else:
            limit = max(1, int(os.getenv("RATE_LIMIT_REQUESTS", "120")))
            bucket_name = "api"

        client_ip = request.client.host if request.client else "unknown"
        key = (bucket_name, client_ip)
        now = time.monotonic()

        with self._lock:
            timestamps = self._hits[key]
            cutoff = now - window
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= limit:
                retry_after = max(1, int(window - (now - timestamps[0])))
                request_id = getattr(request.state, "request_id", None)
                return JSONResponse(
                    status_code=429,
                    content={
                        "status": "error",
                        "detail": "Rate limit exceeded. Please try again later.",
                        "request_id": request_id,
                    },
                    headers={"Retry-After": str(retry_after)},
                )

            timestamps.append(now)

        return await call_next(request)
