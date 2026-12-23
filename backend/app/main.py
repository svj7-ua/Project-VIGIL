"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import __version__
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.limits import UploadSizeLimitMiddleware
from app.core.middleware import SecurityHeadersMiddleware
from app.core.ratelimit import RateLimiter
from app.core.spa import mount_frontend
from app.modules.activity.router import router as activity_router
from app.modules.auth.router import router as auth_router
from app.modules.commands.router import router as commands_router
from app.modules.credentials.router import router as credentials_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.evidence.router import router as evidence_router
from app.modules.export.router import router as export_router
from app.modules.findings.router import router as findings_router
from app.modules.flags.router import router as flags_router
from app.modules.hosts.router import router as hosts_router
from app.modules.imports.router import router as imports_router
from app.modules.journal.router import router as journal_router
from app.modules.notes.router import router as notes_router
from app.modules.ports.router import router as ports_router
from app.modules.projects.router import router as projects_router
from app.modules.report.router import router as report_router
from app.modules.search.router import router as search_router
from app.modules.system.router import router as system_router
from app.modules.targets.router import router as targets_router
from app.modules.vulnerabilities.router import router as vulnerabilities_router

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

    app.state.settings = settings
    app.state.login_limiter = RateLimiter(settings.login_rate_limit_per_minute)

    app.add_middleware(UploadSizeLimitMiddleware, max_upload_mb=lambda: settings.max_upload_mb)
    app.add_middleware(SecurityHeadersMiddleware)
    # Added last = outermost: rejects foreign Host headers (DNS rebinding) before anything runs.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    register_error_handlers(app)

    app.include_router(system_router, prefix=API_PREFIX)
    app.include_router(auth_router, prefix=API_PREFIX)
    app.include_router(projects_router, prefix=API_PREFIX)
    app.include_router(targets_router, prefix=API_PREFIX)
    app.include_router(hosts_router, prefix=API_PREFIX)
    app.include_router(ports_router, prefix=API_PREFIX)
    app.include_router(vulnerabilities_router, prefix=API_PREFIX)
    app.include_router(findings_router, prefix=API_PREFIX)
    app.include_router(evidence_router, prefix=API_PREFIX)
    app.include_router(notes_router, prefix=API_PREFIX)
    app.include_router(journal_router, prefix=API_PREFIX)
    app.include_router(commands_router, prefix=API_PREFIX)
    app.include_router(credentials_router, prefix=API_PREFIX)
    app.include_router(flags_router, prefix=API_PREFIX)
    app.include_router(activity_router, prefix=API_PREFIX)
    app.include_router(dashboard_router, prefix=API_PREFIX)
    app.include_router(search_router, prefix=API_PREFIX)
    app.include_router(export_router, prefix=API_PREFIX)
    app.include_router(imports_router, prefix=API_PREFIX)
    app.include_router(report_router, prefix=API_PREFIX)
    # Must stay last: its catch-all route would otherwise shadow later routes.
    mount_frontend(app, settings.frontend_dist)

    return app


app = create_app()
