"""Prometheus metrics for observability.

Defines counters, histograms, and gauges for:
- HTTP requests (count, duration, status)
- Database queries (count, duration)
- External service calls (LLM, OCR)
- Circuit breaker state
- Business events (scans created, analyses run)
"""

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

# ── HTTP metrics ───────────────────────────────────────────────

HTTP_REQUESTS_TOTAL = Counter(
    "nutrilens_http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status_code"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "nutrilens_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)

# ── Database metrics ───────────────────────────────────────────

DB_QUERIES_TOTAL = Counter(
    "nutrilens_db_queries_total",
    "Total number of database queries",
    ["operation", "table"],
)

DB_QUERY_DURATION_SECONDS = Histogram(
    "nutrilens_db_query_duration_seconds",
    "Database query duration in seconds",
    ["operation", "table"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1),
)

DB_QUERY_SLOW_TOTAL = Counter(
    "nutrilens_db_query_slow_total",
    "Total number of slow database queries (exceeds threshold)",
    ["operation", "table"],
)

# ── External service metrics ───────────────────────────────────

OLLAMA_REQUESTS_TOTAL = Counter(
    "nutrilens_ollama_requests_total",
    "Total number of Ollama LLM requests",
    ["status"],  # success | error | circuit_open
)

OLLAMA_REQUEST_DURATION_SECONDS = Histogram(
    "nutrilens_ollama_request_duration_seconds",
    "Ollama request duration in seconds",
    buckets=(0.5, 1, 2, 5, 10, 20, 30),
)

# ── Circuit breaker metrics ────────────────────────────────────

CIRCUIT_BREAKER_STATE = Gauge(
    "nutrilens_circuit_breaker_state",
    "Circuit breaker state (0=closed, 1=half_open, 2=open)",
    ["name"],
)

# ── Business metrics ───────────────────────────────────────────

SCANS_CREATED_TOTAL = Counter(
    "nutrilens_scans_created_total",
    "Total number of scan sessions created",
    ["input_type"],  # barcode | image
)

ANALYSES_COMPLETED_TOTAL = Counter(
    "nutrilens_analyses_completed_total",
    "Total number of analyses completed",
)

USERS_REGISTERED_TOTAL = Counter(
    "nutrilens_users_registered_total",
    "Total number of user registrations",
)

# ── Helpers ────────────────────────────────────────────────────

_STATE_MAP = {"closed": 0, "half_open": 1, "open": 2}


def set_circuit_breaker_state(name: str, state_str: str) -> None:
    """Set the circuit breaker gauge for a named breaker."""
    CIRCUIT_BREAKER_STATE.labels(name=name).set(_STATE_MAP.get(state_str, -1))


def metrics_page() -> tuple[str, str]:
    """Return Prometheus text format and content type."""
    return generate_latest().decode("utf-8"), CONTENT_TYPE_LATEST