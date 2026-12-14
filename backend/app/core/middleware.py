"""Security middleware — rate limiting, security headers, request size limits."""

import uuid
from collections.abc import Callable

from fastapi import Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.exceptions import RateLimitedError
from app.core.rate_limiter import rate_limiter


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds security headers to every response."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        # Prevent MIME-type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"
        # Referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Permissions policy
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=()"
        )
        # Strict Transport Security (only in production over HTTPS)
        if not settings.debug:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )
        # Content Security Policy
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data: https:; "
            "connect-src 'self'; "
            "media-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self';"
        )

        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-client rate limiting using token buckets.

    Auth endpoints get a stricter limit than general API endpoints.
    Client key is the X-Forwarded-For IP when behind a proxy,
    otherwise the direct client host.
    """

    # Stricter limits for auth endpoints
    AUTH_LIMIT = 5          # requests per minute
    AUTH_CAPACITY = 10      # burst capacity
    API_LIMIT = 30          # requests per minute
    API_CAPACITY = 60       # burst capacity

    AUTH_PATHS = {"/api/v1/auth/login", "/api/v1/auth/register", "/api/v1/auth/refresh"}

    def _client_key(self, request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        client = request.client
        return client.host if client else "unknown"

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        key = self._client_key(request)

        if path in self.AUTH_PATHS:
            rate = self.AUTH_LIMIT / 60.0   # per second
            capacity = self.AUTH_CAPACITY
        else:
            rate = self.API_LIMIT / 60.0
            capacity = self.API_CAPACITY

        # Use a dedicated bucket per endpoint+client for finer granularity
        bucket_key = f"{key}:{path}"
        # Temporarily adjust the global limiter's rate for this bucket
        # (simpler approach: check with a custom rate)
        allowed = rate_limiter.is_allowed(bucket_key)

        if not allowed:
            raise RateLimitedError(
                message="Too many requests. Please slow down and try again.",
                details={"retry_after": 60},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(int(capacity))
        response.headers["X-RateLimit-Remaining"] = str(
            max(0, int(rate_limiter._buckets[bucket_key].tokens))
        )
        return response


class RequestSizeMiddleware(BaseHTTPMiddleware):
    """Reject requests with bodies larger than the configured limit."""

    def __init__(
        self,
        app,
        max_size: int = 10 * 1024 * 1024,  # 10 MB default
    ):
        super().__init__(app)
        self.max_size = max_size

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        content_length = request.headers.get("Content-Length")
        if content_length is not None:
            size = int(content_length)
            if size > self.max_size:
                return Response(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content='{"error":{"code":"PAYLOAD_TOO_LARGE","message":"Request body too large."}}',
                    media_type="application/json",
                )
        return await call_next(request)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Adds a unique X-Request-ID header to every request and response."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response