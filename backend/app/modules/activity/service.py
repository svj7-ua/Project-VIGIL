"""Project activity timeline. Called by the other services; never by routers directly."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.activity.models import ActivityEvent
from app.modules.activity.schemas import ActivityOut
from app.modules.auth.models import User


def record(
    db: Session,
    *,
    project_id: uuid.UUID,
    user_id: uuid.UUID | None,
    entity_type: str,
    entity_id: uuid.UUID | None,
    action: str,
    summary: str | None = None,
    changes: dict[str, Any] | None = None,
) -> ActivityEvent:
    """Append an event (e.g. ``host`` / ``created``). ``changes`` maps field -> [old, new]."""
    event = ActivityEvent(
        project_id=project_id,
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        summary=summary[:300] if summary else None,
        changes=changes or {},
    )
    db.add(event)
    return event


def diff(old: dict[str, Any], new: dict[str, Any]) -> dict[str, list[Any]]:
    """Fields whose value differs, as ``{field: [old, new]}`` (values stringified for JSON)."""
    out: dict[str, list[Any]] = {}
    for key, new_value in new.items():
        old_value = old.get(key)
        if old_value != new_value:
            out[key] = [_plain(old_value), _plain(new_value)]
    return out


def _plain(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, list | tuple | set):
        return [_plain(v) for v in value]
    return getattr(value, "value", None) if hasattr(value, "value") else str(value)


def to_out(db: Session, rows: list[ActivityEvent]) -> list[ActivityOut]:
    """Events with the display name of their author (one query for all of them)."""
    user_ids = {r.user_id for r in rows if r.user_id}
    names: dict[uuid.UUID, str] = {}
    if user_ids:
        for uid, display, username in db.execute(
            select(User.id, User.display_name, User.username).where(User.id.in_(user_ids))
        ):
            names[uid] = display or username
    items = []
    for r in rows:
        out = ActivityOut.model_validate(r)
        out.user_name = names.get(r.user_id) if r.user_id else None
        items.append(out)
    return items


def recent(db: Session, project_id: uuid.UUID, limit: int = 10) -> list[ActivityOut]:
    stmt = (
        select(ActivityEvent)
        .where(ActivityEvent.project_id == project_id)
        .order_by(ActivityEvent.occurred_at.desc(), ActivityEvent.id)
        .limit(limit)
    )
    return to_out(db, list(db.scalars(stmt)))
