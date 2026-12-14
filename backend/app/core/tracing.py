"""OpenTelemetry distributed tracing setup.

Configures a TracerProvider with OTLP exporter (when OTEL_EXPORTER_OTLP_ENDPOINT
is set) or a console exporter for local development. Instruments FastAPI and
SQLAlchemy automatically.
"""

import logging
import os

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter,
)
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
)

logger = logging.getLogger("nutrilens.tracing")


def setup_tracing(app=None, service_name: str = "nutrilens-backend") -> None:
    """Initialize OpenTelemetry tracing.

    If ``app`` is provided, the FastAPI and SQLAlchemy instrumentors are
    attached immediately.
    """
    resource = Resource.create({SERVICE_NAME: service_name})
    provider = TracerProvider(resource=resource)

    # Choose exporter based on environment
    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    if otlp_endpoint:
        exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
        logger.info("OTLP trace exporter configured: %s", otlp_endpoint)
    else:
        exporter = ConsoleSpanExporter()
        logger.info("Console trace exporter configured (local development)")

    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    if app is not None:
        FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
        SQLAlchemyInstrumentor().instrument(
            tracer_provider=provider, enable_commenter=True
        )
        logger.info("FastAPI + SQLAlchemy instrumentors attached")


def get_tracer(name: str = "nutrilens") -> trace.Tracer:
    """Return a tracer for the given name."""
    return trace.get_tracer(name)