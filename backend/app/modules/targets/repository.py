from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.targets.models import Target
from app.shared.enums import TargetType
from app.shared.pagination import PageParams
from app.shared.persistence import escape_like


def get(db: Session, project_id: uuid.UUID, target_id: uuid.UUID) -> Target | None:
    return db.scalar(select(Target).where(Target.id == target_id, Target.project_id == project_id))


def find_duplicate(
    db: Session,
    project_id: uuid.UUID,
    type_: TargetType,
    value: str,
    *,
    exclude_id: uuid.UUID | None = None,
) -> Target | None:
    stmt = select(Target).where(
        Target.project_id == project_id, Target.type == type_, Target.value == value
    )
    if exclude_id is not None:
        stmt = stmt.where(Target.id != exclude_id)
    return db.scalar(stmt)


def search(
    db: Session,
    project_id: uuid.UUID,
    page: PageParams,
    *,
    q: str | None = None,
    type_: TargetType | None = None,
    in_scope: bool | None = None,
) -> tuple[list[Target], int]:
    stmt = select(Target).where(Target.project_id == project_id)
    if q:
        like = f"%{escape_like(q)}%"
        stmt = stmt.where(
            Target.value.ilike(like, escape="\\") | Target.label.ilike(like, escape="\\")
        )
    if type_ is not None:
        stmt = stmt.where(Target.type == type_)
    if in_scope is not None:
        stmt = stmt.where(Target.in_scope == in_scope)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Target.created_at.desc()).limit(page.limit).offset(page.offset)
    ).all()
    return list(rows), total
