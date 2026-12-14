"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import __version__
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.middleware import SecurityHeadersMiddleware
from app.modules.system.router import router as system_router

API_PREFIX = "/api"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=logging.INFO)

    docs_enabled = not settings.is_production
    app = FastAPI(
        title="VIGIL API",
        version=__version__,
        docs_url=f"{API_PREFIX}/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url=f"{API_PREFIX}/openapi.json" if docs_enabled else None,
    )

    app.add_middleware(SecurityHeadersMiddleware)
    # Added last = outermost: rejects foreign Host headers (DNS rebinding) before anything runs.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    register_error_handlers(app)

    app.include_router(system_router, prefix=API_PREFIX)
    # Domain routers (projects, targets, hosts, ...) are registered here from Phase 2.

    return app


app = create_app()
