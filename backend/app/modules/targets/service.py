from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.modules.activity import service as activity
from app.modules.projects.service import ProjectContext
from app.modules.targets import repository as repo
from app.modules.targets.models import Target
from app.modules.targets.schemas import TargetCreate, TargetOut, TargetUpdate
from app.shared.enums import TargetType
from app.shared.pagination import Page, PageParams
from app.shared.persistence import flush_or_conflict
from app.shared.validators import normalize_target

_UPDATABLE = ("type", "value", "label", "in_scope", "description")


def _normalize(type_: TargetType, value: str) -> str:
    try:
        return normalize_target(type_, value)
    except ValueError as exc:
        raise ValidationFailedError(str(exc), target_type=type_.value) from exc


def get_target(db: Session, ctx: ProjectContext, target_id: uuid.UUID) -> Target:
    target = repo.get(db, ctx.project.id, target_id)
    if target is None:
        raise NotFoundError("target.not_found")
    return target


def list_targets(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None,
    type_: TargetType | None,
    in_scope: bool | None,
) -> Page[TargetOut]:
    rows, total = repo.search(db, ctx.project.id, page, q=q, type_=type_, in_scope=in_scope)
    return Page[TargetOut](
        items=[TargetOut.model_validate(r) for r in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


def create_target(db: Session, ctx: ProjectContext, data: TargetCreate) -> Target:
    value = _normalize(data.type, data.value)
    if repo.find_duplicate(db, ctx.project.id, data.type, value):
        raise ConflictError("target.duplicate")
    target = Target(
        project_id=ctx.project.id,
        type=data.type,
        value=value,
        label=data.label or None,
        in_scope=data.in_scope,
        description=data.description,
    )
    db.add(target)
    flush_or_conflict(db, "target.duplicate")
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="target",
        entity_id=target.id,
        action="created",
        summary=f"{target.type.value}: {target.value}",
    )
    return target


def update_target(
    db: Session, ctx: ProjectContext, target_id: uuid.UUID, data: TargetUpdate
) -> Target:
    target = get_target(db, ctx, target_id)
    fields = data.model_dump(exclude_unset=True)
    for required in ("type", "value", "in_scope", "description"):
        if fields.get(required, 0) is None:
            del fields[required]
    old = {k: getattr(target, k) for k in _UPDATABLE}

    new_type = fields.get("type", target.type)
    new_value = _normalize(new_type, fields.get("value", target.value))
    fields["value"] = new_value  # re-validate even if only the type changed
    if repo.find_duplicate(db, ctx.project.id, new_type, new_value, exclude_id=target.id):
        raise ConflictError("target.duplicate")
    if "label" in fields:
        fields["label"] = fields["label"] or None

    for key, value in fields.items():
        setattr(target, key, value)
    flush_or_conflict(db, "target.duplicate")
    changes = activity.diff(old, {k: getattr(target, k) for k in _UPDATABLE})
    if changes:
        activity.record(
            db,
            project_id=ctx.project.id,
            user_id=ctx.user.id,
            entity_type="target",
            entity_id=target.id,
            action="updated",
            summary=target.value,
            changes=changes,
        )
    return target


def delete_target(db: Session, ctx: ProjectContext, target_id: uuid.UUID) -> None:
    target = get_target(db, ctx, target_id)
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="target",
        entity_id=target.id,
        action="deleted",
        summary=target.value,
    )
    db.delete(target)  # hosts keep existing: hosts.target_id is SET NULL
