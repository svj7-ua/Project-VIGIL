"""Command library: stored and searched, never executed."""

from __future__ import annotations

import json
import uuid

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.activity import service as activity
from app.modules.commands.models import SavedCommand
from app.modules.commands.schemas import CommandCreate, CommandOut, CommandUpdate
from app.modules.projects.service import ProjectContext
from app.shared.pagination import Page, PageParams
from app.shared.persistence import escape_like


def _get(db: Session, ctx: ProjectContext, command_id: uuid.UUID) -> SavedCommand:
    cmd = db.scalar(
        select(SavedCommand).where(
            SavedCommand.id == command_id, SavedCommand.project_id == ctx.project.id
        )
    )
    if cmd is None:
        raise NotFoundError("command.not_found")
    return cmd


def _record(db: Session, ctx: ProjectContext, cmd: SavedCommand, action: str) -> None:
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="command",
        entity_id=cmd.id,
        action=action,
        summary=cmd.name,
    )


def list_commands(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None = None,
    tool: str | None = None,
    category: str | None = None,
    tag: str | None = None,
) -> Page[CommandOut]:
    C = SavedCommand
    stmt = select(C).where(C.project_id == ctx.project.id)
    if q:
        like = f"%{escape_like(q)}%"
        stmt = stmt.where(
            or_(
                *(col.ilike(like, escape="\\") for col in (C.name, C.description, C.syntax, C.tool))
            )
        )
    if tool:
        stmt = stmt.where(func.lower(C.tool) == tool.lower())
    if category:
        stmt = stmt.where(C.category == category)
    if tag:
        pattern = f"%{escape_like(json.dumps(tag))}%"
        stmt = stmt.where(cast(C.tags, String).ilike(pattern, escape="\\"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(func.lower(C.name), C.id).limit(page.limit).offset(page.offset)
    ).all()
    return Page[CommandOut](
        items=[CommandOut.model_validate(r) for r in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


def create_command(db: Session, ctx: ProjectContext, data: CommandCreate) -> CommandOut:
    cmd = SavedCommand(
        project_id=ctx.project.id,
        name=data.name,
        description=data.description,
        tool=data.tool or None,
        syntax=data.syntax,
        parameters=[p.model_dump() for p in data.parameters],
        expected_output=data.expected_output,
        category=data.category,
        tags=data.tags,
    )
    db.add(cmd)
    db.flush()
    _record(db, ctx, cmd, "created")
    return CommandOut.model_validate(cmd)


def update_command(
    db: Session, ctx: ProjectContext, command_id: uuid.UUID, data: CommandUpdate
) -> CommandOut:
    cmd = _get(db, ctx, command_id)
    sent = data.model_dump(exclude_unset=True)
    for field in ("name", "description", "syntax", "expected_output", "tags", "parameters"):
        if field in sent and sent[field] is not None:
            setattr(cmd, field, sent[field])
    for field in ("tool", "category"):
        if field in sent:
            setattr(cmd, field, sent[field] or None)
    db.flush()
    _record(db, ctx, cmd, "updated")
    return CommandOut.model_validate(cmd)


def delete_command(db: Session, ctx: ProjectContext, command_id: uuid.UUID) -> None:
    cmd = _get(db, ctx, command_id)
    _record(db, ctx, cmd, "deleted")
    db.delete(cmd)
