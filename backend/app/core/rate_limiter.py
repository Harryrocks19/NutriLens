"""In-memory token-bucket rate limiter for FastAPI.

Tracks requests per client key (IP or user_id) and rejects
requests that exceed the configured rate. Not distributed —
suitable for single-instance deployments; Phase 21 can swap
in a Redis-backed implementation.
"""

import time
from collections import defaultdict
from threading import Lock


class TokenBucket:
    """Token bucket rate limiter for a single client key."""

    def __init__(self, rate: float, capacity: int):
        self.rate = rate          # tokens per second
        self.capacity = capacity  # max tokens in bucket
        self.tokens = float(capacity)
        self.last_update = time.monotonic()
        self._lock = Lock()

    def consume(self, tokens: int = 1) -> bool:
        """Try to consume `tokens` from the bucket. Returns True if allowed."""
        with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_update
            self.last_update = now
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            return False


class RateLimiter:
    """Global rate limiter keyed by client identifier."""

    def __init__(self, default_rate: float = 10.0, default_capacity: int = 20):
        self.default_rate = default_rate
        self.default_capacity = default_capacity
        self._buckets: dict[str, TokenBucket] = defaultdict(
            lambda: TokenBucket(default_rate, default_capacity)
        )
        self._lock = Lock()

    def is_allowed(self, key: str, tokens: int = 1) -> bool:
        with self._lock:
            bucket = self._buckets[key]
        return bucket.consume(tokens)

    def cleanup_stale(self, max_age_seconds: float = 3600) -> None:
        """Remove buckets that haven't been used recently."""
        now = time.monotonic()
        with self._lock:
            stale = [
                k
                for k, b in self._buckets.items()
                if now - b.last_update > max_age_seconds
            ]
            for k in stale:
                del self._buckets[k]


# Global instance
rate_limiter = RateLimiter()