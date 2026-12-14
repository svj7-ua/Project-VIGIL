"""Notes on the project or on one asset (host, port, vulnerability, finding)."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError
from app.modules.activity import service as activity
from app.modules.findings import repository as findings_repo
from app.modules.hosts import service as hosts_service
from app.modules.notes import repository as repo
from app.modules.notes.models import Note
from app.modules.notes.schemas import NoteCreate, NoteOut, NoteUpdate
from app.modules.ports import repository as ports_repo
from app.modules.projects.service import ProjectContext
from app.modules.vulnerabilities import repository as vulns_repo
from app.shared.enums import ProjectRole
from app.shared.pagination import Page, PageParams


def _can_edit(ctx: ProjectContext, note: Note) -> bool:
    return ctx.role is ProjectRole.OWNER or (
        note.author_id is not None and note.author_id == ctx.user.id
    )


def _outs(db: Session, ctx: ProjectContext, notes: list[Note]) -> list[NoteOut]:
    names = repo.author_names(db, {n.author_id for n in notes if n.author_id})
    out = []
    for n in notes:
        data = NoteOut.model_validate(n)
        data.author_name = names.get(n.author_id) if n.author_id else None
        data.can_edit = _can_edit(ctx, n) and ctx.role is not ProjectRole.VIEWER
        out.append(data)
    return out


def _check_target(db: Session, ctx: ProjectContext, data: NoteCreate) -> None:
    """The referenced asset must exist in *this* project."""
    pid = ctx.project.id
    if data.host_id is not None:
        hosts_service.get_host(db, ctx, data.host_id)
    elif data.port_id is not None:
        if ports_repo.get_with_host(db, pid, data.port_id) is None:
            raise NotFoundError("port.not_found")
    elif data.vulnerability_id is not None:
        if vulns_repo.get(db, pid, data.vulnerability_id) is None:
            raise NotFoundError("vulnerability.not_found")
    elif data.finding_id is not None and findings_repo.get(db, pid, data.finding_id) is None:
        raise NotFoundError("finding.not_found")


def _summary(body: str) -> str:
    return " ".join(body.split())[:120]


def list_notes(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None,
    host_id: uuid.UUID | None,
    port_id: uuid.UUID | None,
    vulnerability_id: uuid.UUID | None,
    finding_id: uuid.UUID | None,
    project_level: bool,
) -> Page[NoteOut]:
    rows, total = repo.search(
        db,
        ctx.project.id,
        page,
        q=q,
        host_id=host_id,
        port_id=port_id,
        vulnerability_id=vulnerability_id,
        finding_id=finding_id,
        project_level=project_level,
    )
    return Page[NoteOut](
        items=_outs(db, ctx, rows), total=total, limit=page.limit, offset=page.offset
    )


def _get(db: Session, ctx: ProjectContext, note_id: uuid.UUID) -> Note:
    note = repo.get(db, ctx.project.id, note_id)
    if note is None:
        raise NotFoundError("note.not_found")
    return note


def create_note(db: Session, ctx: ProjectContext, data: NoteCreate) -> NoteOut:
    _check_target(db, ctx, data)
    note = Note(project_id=ctx.project.id, author_id=ctx.user.id, **data.model_dump())
    db.add(note)
    db.flush()
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="note",
        entity_id=note.id,
        action="created",
        summary=_summary(note.body),
    )
    return _outs(db, ctx, [note])[0]


def update_note(db: Session, ctx: ProjectContext, note_id: uuid.UUID, data: NoteUpdate) -> NoteOut:
    note = _get(db, ctx, note_id)
    if not _can_edit(ctx, note):
        raise ForbiddenError("note.not_author")
    if note.body != data.body:
        note.body = data.body
        db.flush()
        activity.record(
            db,
            project_id=ctx.project.id,
            user_id=ctx.user.id,
            entity_type="note",
            entity_id=note.id,
            action="updated",
            summary=_summary(note.body),
        )
    return _outs(db, ctx, [note])[0]


def delete_note(db: Session, ctx: ProjectContext, note_id: uuid.UUID) -> None:
    note = _get(db, ctx, note_id)
    if not _can_edit(ctx, note):
        raise ForbiddenError("note.not_author")
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="note",
        entity_id=note.id,
        action="deleted",
        summary=_summary(note.body),
    )
    db.delete(note)
