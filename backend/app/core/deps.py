"""FastAPI dependencies: settings, DB session, authentication and CSRF.

Project-level authorisation lives in ``app.modules.projects.deps``.
"""

from __future__ import annotations

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_db
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import hash_token, tokens_match
from app.modules.auth import service as auth_service
from app.modules.auth.service import AuthContext

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# scope="function": commit before the response is sent. The default ("request") ends the
# dependency after the response, so a client refetching at once could read uncommitted data.
DbSession = Annotated[Session, Depends(get_db, scope="function")]


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


AppSettings = Annotated[Settings, Depends(get_app_settings)]


def client_info(request: Request) -> tuple[str | None, str | None]:
    ip = request.client.host if request.client else None
    return ip, request.headers.get("user-agent")


def current_auth(request: Request, db: DbSession, settings: AppSettings) -> AuthContext:
    """Authenticate the session cookie and, for state-changing requests, check the CSRF token."""
    if not settings.auth_enabled:
        require_same_origin(request)
        return auth_service.local_context(db)
    token = request.cookies.get(settings.cookie_name)
    ctx = auth_service.resolve_session(db, token, settings) if token else None
    if ctx is None:
        raise UnauthorizedError("auth.required")
    if request.method not in SAFE_METHODS:
        header = request.headers.get("x-csrf-token", "")
        if not header or not tokens_match(hash_token(header), ctx.session.csrf_token_hash):
            raise ForbiddenError("auth.csrf_invalid")
    return ctx


def require_same_origin(request: Request) -> None:
    """Personal mode has no session cookie, so only our own pages may talk to the API.

    Every browser request carries `Sec-Fetch-Site`; anything but `same-origin` (our pages) or
    `none` (typed address, bookmark) is refused, for reads too, so another site cannot trigger
    exports or probe responses. Old browsers without Fetch Metadata fall back to comparing the
    `Origin` of writes with this request's `Host`. Scripts and curl send neither header and are
    allowed: anything on this machine can reach the port (see docs/SECURITY.md).
    """
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        if site not in ("same-origin", "none"):
            raise ForbiddenError("auth.csrf_invalid")
        return
    origin = request.headers.get("origin")
    if origin is not None and request.method not in SAFE_METHODS:
        host = request.headers.get("host", "")
        if urlsplit(origin).netloc != host or origin == "null":
            raise ForbiddenError("auth.csrf_invalid")


def require_same_site_json(request: Request) -> None:
    """Guard for the POST routes that have no session (setup, login).

    They cannot use the CSRF token, so a hostile web page could otherwise create the first
    account or lock a user out with a "simple" cross-site request. Browsers always label those
    with `Sec-Fetch-Site`, and a JSON body forces a CORS preflight that we never grant.
    """
    site = request.headers.get("sec-fetch-site")
    if site is not None and site not in ("same-origin", "none"):
        raise ForbiddenError("auth.csrf_invalid")
    if not request.headers.get("content-type", "").lower().startswith("application/json"):
        raise ForbiddenError("auth.csrf_invalid")


SameSiteJson = Depends(require_same_site_json)

CurrentAuth = Annotated[AuthContext, Depends(current_auth)]
