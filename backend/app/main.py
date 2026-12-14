from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger, setup_logging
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
