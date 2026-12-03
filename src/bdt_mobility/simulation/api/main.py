"""FastAPI entry point — REST API over the mobility computation backend.

Run with::

    uv run uvicorn bdt_mobility.simulation.api.main:app --host 127.0.0.1 --port 8001 \
        --log-config uvicorn_log_config.json
"""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from bdt_mobility.simulation.api import registry
from bdt_mobility.simulation.api.health import router as health_router
from bdt_mobility.simulation.api.logging_config import configure_logging
from bdt_mobility.simulation.api.routes import router

APP_VERSION = version("bdt_mobility")


def _get_cors_allowed_origins() -> list[str]:
    # Default "*" with credentials allowed: browsers from any origin may call the API.
    # Acceptable while the API has no authentication and runs on a private network;
    # set CORS_ALLOWED_ORIGINS when exposing it.
    configured_origins = os.getenv("CORS_ALLOWED_ORIGINS", "*")
    return [origin.strip() for origin in configured_origins.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Configure logging and build the backends before serving: missing data stops the startup."""
    configure_logging()
    registry.warm_up()
    logging.getLogger(__name__).info("Backends ready: %s", ", ".join(registry.BACKEND_REGISTRY))
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title="Bologna Digital Twin — Mobility API",
        version=APP_VERSION,
        description="REST layer over the mobility computation backend.",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=_get_cors_allowed_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    application.include_router(router)
    application.include_router(health_router)
    return application


app = create_app()
