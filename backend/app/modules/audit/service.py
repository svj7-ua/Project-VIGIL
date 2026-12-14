"""Security audit log (append-only). Never store passwords or tokens in ``details``."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLogEntry
from app.modules.auth.models import User


def log(
    db: Session,
    event: str,
    *,
    user_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    **details: Any,
) -> AuditLogEntry:
    username = db.scalar(select(User.username).where(User.id == user_id)) if user_id else None
    entry = AuditLogEntry(
        event=event,
        user_id=user_id,
        username=username,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:512] or None,
        details=details,
    )
    db.add(entry)
    return entry
