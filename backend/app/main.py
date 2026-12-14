import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.core.circuit_breaker import ollama_circuit_breaker
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger, setup_logging
from app.core.metrics import (
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_TOTAL,
    metrics_page,
    set_circuit_breaker_state,
)
from app.core.middleware import (
    RateLimitMiddleware,
    RequestIDMiddleware,
    RequestSizeMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.tracing import setup_tracing
from app.routers import (
    auth,
    explanation,
    health,
    ingredient,
    nutrition,
    personalization,
    product,
    recommendation,
    scan,
    user,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    setup_tracing(app)
    set_circuit_breaker_state("ollama", ollama_circuit_breaker.state.value)
    logger.info("NutriLens API starting — version 0.1.0")
    yield
    logger.info("NutriLens API shutting down")


app = FastAPI(
    title="NutriLens API",
    version="0.1.0",
    description="AI-powered food intelligence API for NutriLens Android app.",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan,
)

# ── Middleware (order matters — outermost first) ───────────────

# 1. Request ID — must be first so downstream middleware can use it
app.add_middleware(RequestIDMiddleware)

# 2. Security headers
app.add_middleware(SecurityHeadersMiddleware)

# 3. Request size limits
app.add_middleware(RequestSizeMiddleware, max_size=10 * 1024 * 1024)

# 4. Rate limiting
app.add_middleware(RateLimitMiddleware)

# 5. Request timing + structured access logging + Prometheus metrics
@app.middleware("http")
async def request_timing_middleware(request: Request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    duration = time.monotonic() - start
    duration_ms = int(duration * 1000)
    request_id = getattr(request.state, "request_id", "-")
    endpoint = request.url.path
    method = request.method
    status_code = str(response.status_code)

    # Prometheus metrics
    HTTP_REQUESTS_TOTAL.labels(method=method, endpoint=endpoint, status_code=status_code).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(method=method, endpoint=endpoint).observe(duration)

    logger.info(
        "request completed",
        extra={
            "request_id": request_id,
            "method": method,
            "path": endpoint,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    response.headers["X-Response-Time"] = f"{duration_ms}ms"
    return response


# ── Metrics endpoint ───────────────────────────────────────────

@app.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    """Prometheus metrics endpoint."""
    content, content_type = metrics_page()
    return Response(content=content, media_type=content_type)

# ── CORS ─────────────────────────────────────────────────────
_origins = ["*"] if settings.debug else settings.allowed_origins_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Exception handlers ────────────────────────────────────────
register_exception_handlers(app)

# ── Routers ───────────────────────────────────────────────────
API_V1 = "/api/v1"

app.include_router(health.router, prefix=API_V1)
app.include_router(auth.router, prefix=API_V1)
app.include_router(user.router, prefix=API_V1)
app.include_router(scan.router, prefix=API_V1)
app.include_router(product.router, prefix=API_V1)
app.include_router(ingredient.router, prefix=API_V1)
app.include_router(nutrition.router, prefix=API_V1)
app.include_router(personalization.router, prefix=API_V1)
app.include_router(recommendation.router, prefix=API_V1)
app.include_router(explanation.router, prefix=API_V1)
