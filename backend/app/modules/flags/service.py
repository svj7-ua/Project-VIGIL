"""CTF flags. The flag value never goes into the activity log."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.errors import NotFoundError, ValidationFailedError
from app.modules.activity import service as activity
from app.modules.flags.models import CtfFlag
from app.modules.flags.schemas import FlagCreate, FlagOut, FlagUpdate
from app.modules.journal import links
from app.modules.journal.models import JournalEntry
from app.modules.projects.service import ProjectContext


def _get(db: Session, ctx: ProjectContext, flag_id: uuid.UUID) -> CtfFlag:
    flag = db.scalar(
        select(CtfFlag).where(CtfFlag.id == flag_id, CtfFlag.project_id == ctx.project.id)
    )
    if flag is None:
        raise NotFoundError("flag.not_found")
    return flag


def _apply_links(
    db: Session,
    ctx: ProjectContext,
    flag: CtfFlag,
    host_id: uuid.UUID | None,
    entry_id: uuid.UUID | None,
    *,
    inherit_host: bool,
) -> None:
    if entry_id is not None:
        entry = db.scalar(
            select(JournalEntry).where(
                JournalEntry.id == entry_id, JournalEntry.project_id == ctx.project.id
            )
        )
        if entry is None:
            raise NotFoundError("journal.not_found")
        if inherit_host and host_id is None:
            host_id = entry.host_id  # the entry already says on which machine
    resolved = links.resolve(db, ctx, host_id=host_id)
    flag.host_id = resolved.host_id
    flag.target_label = resolved.target_label
    flag.journal_entry_id = entry_id


def _record(db: Session, ctx: ProjectContext, flag: CtfFlag, action: str) -> None:
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="flag",
        entity_id=flag.id,
        action=action,
        summary=flag.name or flag.kind,
    )


def list_flags(db: Session, ctx: ProjectContext) -> list[FlagOut]:
    rows = db.scalars(
        select(CtfFlag)
        .where(CtfFlag.project_id == ctx.project.id)
        .order_by(CtfFlag.captured_at, CtfFlag.id)
    ).all()
    return [FlagOut.model_validate(r) for r in rows]


def create_flag(db: Session, ctx: ProjectContext, data: FlagCreate) -> FlagOut:
    if not data.value and not data.name:
        raise ValidationFailedError("flag.empty")
    flag = CtfFlag(
        project_id=ctx.project.id,
        kind=data.kind,
        name=data.name,
        value=data.value,
        captured_at=data.captured_at or utcnow(),
        location=data.location,
        method=data.method,
    )
    _apply_links(
        db,
        ctx,
        flag,
        data.host_id,
        data.journal_entry_id,
        inherit_host="host_id" not in data.model_fields_set,
    )
    db.add(flag)
    db.flush()
    _record(db, ctx, flag, "created")
    return FlagOut.model_validate(flag)


def update_flag(db: Session, ctx: ProjectContext, flag_id: uuid.UUID, data: FlagUpdate) -> FlagOut:
    flag = _get(db, ctx, flag_id)
    sent = data.model_dump(exclude_unset=True)
    for field in ("kind", "name", "value", "captured_at", "location", "method"):
        if field in sent and sent[field] is not None:
            setattr(flag, field, sent[field])
    if "host_id" in sent or "journal_entry_id" in sent:
        _apply_links(
            db,
            ctx,
            flag,
            sent.get("host_id", flag.host_id),
            sent.get("journal_entry_id", flag.journal_entry_id),
            inherit_host="host_id" not in sent,
        )
    if not flag.value and not flag.name:
        raise ValidationFailedError("flag.empty")
    db.flush()
    _record(db, ctx, flag, "updated")
    return FlagOut.model_validate(flag)


def delete_flag(db: Session, ctx: ProjectContext, flag_id: uuid.UUID) -> None:
    flag = _get(db, ctx, flag_id)
    _record(db, ctx, flag, "deleted")
    db.delete(flag)
