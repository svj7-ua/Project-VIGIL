from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.notes.models import Note
from app.shared.pagination import PageParams
from app.shared.persistence import escape_like


def get(db: Session, project_id: uuid.UUID, note_id: uuid.UUID) -> Note | None:
    return db.scalar(select(Note).where(Note.id == note_id, Note.project_id == project_id))


def search(
    db: Session,
    project_id: uuid.UUID,
    page: PageParams,
    *,
    q: str | None,
    host_id: uuid.UUID | None,
    port_id: uuid.UUID | None,
    vulnerability_id: uuid.UUID | None,
    finding_id: uuid.UUID | None,
    project_level: bool,
) -> tuple[list[Note], int]:
    stmt = select(Note).where(Note.project_id == project_id)
    if q:
        stmt = stmt.where(Note.body.ilike(f"%{escape_like(q)}%", escape="\\"))
    if host_id is not None:
        stmt = stmt.where(Note.host_id == host_id)
    if port_id is not None:
        stmt = stmt.where(Note.port_id == port_id)
    if vulnerability_id is not None:
        stmt = stmt.where(Note.vulnerability_id == vulnerability_id)
    if finding_id is not None:
        stmt = stmt.where(Note.finding_id == finding_id)
    if project_level:
        stmt = stmt.where(
            Note.host_id.is_(None),
            Note.port_id.is_(None),
            Note.service_id.is_(None),
            Note.vulnerability_id.is_(None),
            Note.finding_id.is_(None),
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Note.created_at.desc(), Note.id).limit(page.limit).offset(page.offset)
    ).all()
    return list(rows), total


def author_names(db: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    rows = db.execute(select(User.id, User.display_name, User.username).where(User.id.in_(ids)))
    return {uid: display or username for uid, display, username in rows}
