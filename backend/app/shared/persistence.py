"""Small helpers around SQLAlchemy persistence shared by the services."""

from __future__ import annotations

from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError


def escape_like(value: str) -> str:
    """Escape ``%``/``_`` so user input is matched literally; use with ``escape="\\\\"``."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def flush_or_conflict(db: Session, code: str, **params: Any) -> None:
    """Flush pending changes; a UNIQUE violation becomes a 409 with a stable error code.

    Services check for duplicates first to give a clean error; this is the backstop for
    races between that check and the insert.
    """
    try:
        db.flush()
    except IntegrityError as exc:
        raise ConflictError(code, **params) from exc
