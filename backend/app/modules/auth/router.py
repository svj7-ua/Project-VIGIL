"""Authentication endpoints: setup, login, logout, profile and password change."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.config import Settings
from app.core.deps import AppSettings, CurrentAuth, DbSession, SameSiteJson, client_info
from app.core.errors import NotFoundError, RateLimitedError
from app.modules.auth import service
from app.modules.auth.schemas import (
    AuthStatus,
    LoginRequest,
    PasswordChange,
    ProfileUpdate,
    SetupRequest,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookies(response: Response, settings: Settings, token: str, csrf: str) -> None:
    common = {
        "max_age": settings.session_absolute_hours * 3600,
        "samesite": "strict",
        "secure": settings.is_production,
        "path": "/",
    }
    response.set_cookie(settings.cookie_name, token, httponly=True, **common)  # type: ignore[arg-type]
    # Readable by the SPA on purpose: it echoes the value in X-CSRF-Token. The server
    # only accepts it if it matches the hash stored with the session.
    response.set_cookie(settings.csrf_cookie_name, csrf, httponly=False, **common)  # type: ignore[arg-type]


def _clear_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(settings.cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


def auth_on(settings: AppSettings) -> None:
    """Sign-in endpoints do not exist in personal mode."""
    if not settings.auth_enabled:
        raise NotFoundError("auth.disabled")


AuthOn = Depends(auth_on)


def _check_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    if not request.app.state.login_limiter.allow(ip):
        raise RateLimitedError


@router.get("/status", response_model=AuthStatus)
def auth_status(db: DbSession, settings: AppSettings) -> AuthStatus:
    if not settings.auth_enabled:
        return AuthStatus(setup_required=False, auth_required=False)
    return AuthStatus(setup_required=service.setup_required(db), auth_required=True)


@router.post(
    "/setup",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[AuthOn, SameSiteJson],
)
def setup(
    data: SetupRequest, request: Request, response: Response, db: DbSession, settings: AppSettings
) -> UserOut:
    _check_rate_limit(request)
    ip, ua = client_info(request)
    user = service.create_first_user(db, data, ip=ip, ua=ua)
    new = service.start_session(db, user, settings, ip=ip, ua=ua)
    _set_cookies(response, settings, new.token, new.csrf_token)
    return UserOut.model_validate(user)


@router.post("/login", response_model=UserOut, dependencies=[AuthOn, SameSiteJson])
def login(
    data: LoginRequest, request: Request, response: Response, db: DbSession, settings: AppSettings
) -> UserOut:
    _check_rate_limit(request)
    ip, ua = client_info(request)
    user, new = service.authenticate(db, data.username, data.password, settings, ip=ip, ua=ua)
    _set_cookies(response, settings, new.token, new.csrf_token)
    return UserOut.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[AuthOn])
def logout(
    request: Request, response: Response, ctx: CurrentAuth, db: DbSession, settings: AppSettings
) -> None:
    ip, ua = client_info(request)
    service.logout(db, ctx, ip=ip, ua=ua)
    _clear_cookies(response, settings)


@router.get("/me", response_model=UserOut)
def me(ctx: CurrentAuth) -> UserOut:
    return UserOut.model_validate(ctx.user)


@router.patch("/me", response_model=UserOut)
def update_me(data: ProfileUpdate, ctx: CurrentAuth, db: DbSession) -> UserOut:
    return UserOut.model_validate(service.update_profile(db, ctx.user, data))


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT, dependencies=[AuthOn])
def change_password(
    data: PasswordChange, request: Request, ctx: CurrentAuth, db: DbSession
) -> None:
    _check_rate_limit(request)  # a stolen session must not be able to brute-force the password
    ip, ua = client_info(request)
    service.change_password(db, ctx, data, ip=ip, ua=ua)
