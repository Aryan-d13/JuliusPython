"""API middleware for request tracing, structured logging, and rate limiting."""

import time
import uuid
from collections import defaultdict
from collections.abc import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from julius.core.logging import get_logger

logger = get_logger("julius.api")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Generates X-Request-ID, instruments latency, and logs structured request metadata."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = request_id

        start_time = time.perf_counter()
        log = logger.bind(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            client_ip=request.client.host if request.client else "unknown",
        )

        try:
            response = await call_next(request)
            duration_ms = (time.perf_counter() - start_time) * 1000
            response.headers["X-Request-ID"] = request_id

            # Suppress verbose logging for repetitive health and metrics checks
            if not request.url.path.endswith(("/health", "/health/queue", "/metrics")):
                log.info(
                    "http_request_finished",
                    status_code=response.status_code,
                    duration_ms=round(duration_ms, 2),
                )
            return response

        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000
            log.exception(
                "http_request_unhandled_exception",
                error=str(exc),
                duration_ms=round(duration_ms, 2),
            )
            return JSONResponse(
                status_code=500,
                headers={"X-Request-ID": request_id},
                content={
                    "error": {
                        "code": "INTERNAL_SERVER_ERROR",
                        "message": "An unexpected server error occurred.",
                    }
                },
            )


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """In-memory sliding window rate limiter per client IP address."""

    def __init__(self, app, requests_per_minute: int = 120) -> None:
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self._clients: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Determine active limit from app state or middleware config
        app_settings = getattr(request.app.state, "settings", None)
        if app_settings is not None and app_settings.rate_limit_requests_per_minute is not None:
            limit = app_settings.rate_limit_requests_per_minute
        else:
            limit = self.requests_per_minute

        # Bypass rate limits for health checks and metrics
        if request.url.path in (
            "/api/v1/health",
            "/api/v1/health/queue",
            "/api/v1/metrics",
            "/metrics",
            "/health",
        ):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window_start = now - 60.0

        # Prune old request timestamps
        timestamps = [t for t in self._clients[client_ip] if t > window_start]
        self._clients[client_ip] = timestamps

        if len(timestamps) >= limit:
            logger.warning(
                "rate_limit_exceeded",
                client_ip=client_ip,
                requests_in_window=len(timestamps),
                limit=limit,
            )
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": f"Rate limit of {limit} requests per minute exceeded. Please retry later.",
                    }
                },
            )

        self._clients[client_ip].append(now)
        return await call_next(request)
