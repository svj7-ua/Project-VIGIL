"""Security audit log (append-only). Never store passwords or tokens in ``details``."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLogEntry


def log(
    db: Session,
    event: str,
    *,
    user_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    **details: Any,
) -> AuditLogEntry:
    entry = AuditLogEntry(
        event=event,
        user_id=user_id,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:512] or None,
        details=details,
    )
    db.add(entry)
    return entry
