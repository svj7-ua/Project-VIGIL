"""Authentication and session logic. Knows nothing about HTTP."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import utcnow
from app.core.errors import ConflictError, UnauthorizedError, ValidationFailedError
from app.core.security import (
    PasswordPolicyError,
    generate_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_password,
)
from app.modules.audit import service as audit
from app.modules.auth import repository as repo
from app.modules.auth.models import User, UserSession
from app.modules.auth.schemas import PasswordChange, ProfileUpdate, SetupRequest
from app.shared.enums import Locale

# How often last_seen_at is written, so reads do not become writes on every request.
_TOUCH_INTERVAL = timedelta(seconds=60)

# Verified against when the user does not exist so that response time does not reveal it.
_DUMMY_HASH = hash_password("dummy-password-for-timing")

INVALID_CREDENTIALS = "auth.invalid_credentials"


@dataclass(frozen=True)
class NewSession:
    token: str
    csrf_token: str
    session: UserSession


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


def setup_required(db: Session) -> bool:
    return repo.count_users(db) == 0


def _hash_or_raise(password: str) -> str:
    try:
        return hash_password(password)
    except PasswordPolicyError as exc:
        raise ValidationFailedError(exc.code) from exc


def create_first_user(db: Session, data: SetupRequest, *, ip: str | None, ua: str | None) -> User:
    """Create the initial account. Only possible while there are no users at all."""
    if not setup_required(db):
        raise ConflictError("setup.already_done")
    user = User(
        username=data.username,
        password_hash=_hash_or_raise(data.password),
        display_name=data.display_name,
        locale=data.locale,
    )
    db.add(user)
    db.flush()  # takes SQLite's write lock: a concurrent setup waits here until we commit
    if repo.count_users(db) > 1:  # someone else won the race
        raise ConflictError("setup.already_done")
    audit.log(db, "setup.completed", user_id=user.id, ip_address=ip, user_agent=ua)
    return user


def _start_session(
    db: Session, user: User, settings: Settings, *, ip: str | None, ua: str | None
) -> NewSession:
    token, csrf = generate_token(), generate_token()
    now = utcnow()
    session = UserSession(
        token_hash=hash_token(token),
        csrf_token_hash=hash_token(csrf),
        user_id=user.id,
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(hours=settings.session_absolute_hours),
        ip_address=ip,
        user_agent=(ua or "")[:512] or None,
    )
    db.add(session)
    db.flush()
    return NewSession(token, csrf, session)


def start_session(
    db: Session, user: User, settings: Settings, *, ip: str | None, ua: str | None
) -> NewSession:
    repo.delete_expired_sessions(db, utcnow())
    return _start_session(db, user, settings, ip=ip, ua=ua)


def authenticate(
    db: Session,
    username: str,
    password: str,
    settings: Settings,
    *,
    ip: str | None,
    ua: str | None,
) -> tuple[User, NewSession]:
    """Verify credentials and open a new session (the old ones are not reused: no fixation).

    Failures are committed *before* raising: the request transaction is rolled back on
    errors, and the failed-attempt counter must survive that.
    """
    now = utcnow()
    user = repo.get_user_by_username(db, username)

    if user is None:
        verify_password(_DUMMY_HASH, password)  # equalise timing
        audit.log(db, "login.failed", ip_address=ip, user_agent=ua, reason="unknown_user")
        db.commit()
        raise UnauthorizedError(INVALID_CREDENTIALS)

    if not user.is_active or (user.locked_until and user.locked_until > now):
        verify_password(_DUMMY_HASH, password)
        audit.log(
            db,
            "login.blocked",
            user_id=user.id,
            ip_address=ip,
            user_agent=ua,
            reason="inactive" if not user.is_active else "locked",
        )
        db.commit()
        raise UnauthorizedError(INVALID_CREDENTIALS)  # same answer: do not reveal the state

    if not verify_password(user.password_hash, password):
        user.failed_login_count += 1
        reason = "bad_password"
        if user.failed_login_count >= settings.login_max_attempts:
            user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
            user.failed_login_count = 0
            reason = "locked_out"
        audit.log(db, "login.failed", user_id=user.id, ip_address=ip, user_agent=ua, reason=reason)
        db.commit()
        raise UnauthorizedError(INVALID_CREDENTIALS)

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    audit.log(db, "login.ok", user_id=user.id, ip_address=ip, user_agent=ua)
    return user, start_session(db, user, settings, ip=ip, ua=ua)


def resolve_session(db: Session, token: str, settings: Settings) -> AuthContext | None:
    """Return the user/session for a cookie token, or None if missing/expired/inactive."""
    session = repo.get_session_by_token_hash(db, hash_token(token))
    if session is None:
        return None
    now = utcnow()
    idle_limit = session.last_seen_at + timedelta(minutes=settings.session_idle_minutes)
    if session.expires_at <= now or idle_limit <= now:
        repo.delete_session(db, session)
        return None
    user = repo.get_user(db, session.user_id)
    if user is None or not user.is_active:
        return None
    if now - session.last_seen_at > _TOUCH_INTERVAL:
        session.last_seen_at = now
    return AuthContext(user, session)


def logout(db: Session, ctx: AuthContext, *, ip: str | None, ua: str | None) -> None:
    repo.delete_session(db, ctx.session)
    audit.log(db, "logout", user_id=ctx.user.id, ip_address=ip, user_agent=ua)


def update_profile(db: Session, user: User, data: ProfileUpdate) -> User:
    fields = data.model_dump(exclude_unset=True)
    if "display_name" in fields:
        user.display_name = fields["display_name"] or None
    if fields.get("locale") is not None:
        user.locale = Locale(fields["locale"])
    if fields.get("theme") is not None:
        user.theme = fields["theme"]
    return user


def change_password(
    db: Session, ctx: AuthContext, data: PasswordChange, *, ip: str | None, ua: str | None
) -> None:
    user = ctx.user
    if not verify_password(user.password_hash, data.current_password):
        raise ValidationFailedError("auth.wrong_current_password")
    user.password_hash = _hash_or_raise(data.new_password)
    repo.delete_user_sessions(db, user.id, except_id=ctx.session.id)  # sign out other devices
    audit.log(db, "password.changed", user_id=user.id, ip_address=ip, user_agent=ua)
