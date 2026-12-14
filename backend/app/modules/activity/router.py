"""Read-only view of the project activity timeline (written by the other services)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from app.core.deps import DbSession
from app.modules.activity.models import ActivityEvent
from app.modules.activity.schemas import ActivityOut
from app.modules.auth.models import User
from app.modules.projects.deps import ProjectReader
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}/activity", tags=["activity"])


@router.get("", response_model=Page[ActivityOut])
def list_activity(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    entity_type: Annotated[str | None, Query(max_length=32)] = None,
    entity_id: uuid.UUID | None = None,
    action: Annotated[str | None, Query(max_length=64)] = None,
    user_id: uuid.UUID | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> Page[ActivityOut]:
    stmt = select(ActivityEvent).where(ActivityEvent.project_id == access.project.id)
    if entity_type:
        stmt = stmt.where(ActivityEvent.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(ActivityEvent.entity_id == entity_id)
    if action:
        stmt = stmt.where(ActivityEvent.action == action)
    if user_id is not None:
        stmt = stmt.where(ActivityEvent.user_id == user_id)
    if since is not None:
        stmt = stmt.where(ActivityEvent.occurred_at >= since)
    if until is not None:
        stmt = stmt.where(ActivityEvent.occurred_at <= until)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(
        db.scalars(
            stmt.order_by(ActivityEvent.occurred_at.desc(), ActivityEvent.id)
            .limit(page.limit)
            .offset(page.offset)
        )
    )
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
    return Page[ActivityOut](items=items, total=total, limit=page.limit, offset=page.offset)
