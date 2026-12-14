"""Circuit breaker for external service calls (Ollama LLM, etc.).

States:
- CLOSED: calls proceed normally; failures increment error count
- OPEN: calls are immediately rejected for a cooldown period
- HALF_OPEN: a single trial call is allowed to test recovery

Thread-safe via a lock per breaker instance.
"""

import time
from enum import StrEnum
from threading import Lock


class CircuitState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """Circuit breaker with configurable failure threshold and cooldown."""

    def __init__(
        self,
        failure_threshold: int = 5,
        cooldown_seconds: float = 30.0,
        half_open_max_calls: int = 1,
    ):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.half_open_max_calls = half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float | None = None
        self._half_open_calls = 0
        self._lock = Lock()

    @property
    def state(self) -> CircuitState:
        with self._lock:
            if (
                self._state == CircuitState.OPEN
                and self._last_failure_time
                and (time.monotonic() - self._last_failure_time)
                >= self.cooldown_seconds
            ):
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
            return self._state

    def record_success(self) -> None:
        with self._lock:
            self._failure_count = 0
            self._state = CircuitState.CLOSED
            self._half_open_calls = 0

    def record_failure(self) -> None:
        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.monotonic()
            if self._state == CircuitState.HALF_OPEN or self._failure_count >= self.failure_threshold:
                self._state = CircuitState.OPEN

    def can_execute(self) -> bool:
        """Returns True if a call is allowed, False if circuit is open."""
        with self._lock:
            # Re-evaluate state (may transition OPEN -> HALF_OPEN after cooldown)
            current = self.state
            if current == CircuitState.OPEN:
                return False
            if current == CircuitState.HALF_OPEN:
                if self._half_open_calls >= self.half_open_max_calls:
                    return False
                self._half_open_calls += 1
            return True

    def __str__(self) -> str:
        return f"CircuitBreaker(state={self.state.value}, failures={self._failure_count})"


# Global circuit breaker for Ollama LLM calls
ollama_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    cooldown_seconds=30.0,
)