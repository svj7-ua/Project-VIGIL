"""Pentest journal: entries, filters, attachments."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import BinaryIO, Literal

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import Settings
from app.core.database import utcnow
from app.core.errors import NotFoundError
from app.core.uploads import file_type_for_mime, store_upload
from app.modules.activity import service as activity
from app.modules.credentials.models import Credential
from app.modules.evidence import repository as evidence_repo
from app.modules.findings.models import Attachment
from app.modules.journal import links
from app.modules.journal.models import JournalAttachment, JournalEntry
from app.modules.journal.schemas import (
    BUILTIN_CATEGORIES,
    CategoriesOut,
    JournalAttachmentOut,
    JournalCreate,
    JournalOut,
    JournalUpdate,
    as_aware,
)
from app.modules.notes.repository import author_names
from app.modules.projects.service import ProjectContext
from app.shared.pagination import Page, PageParams
from app.shared.persistence import escape_like

LINK_FIELDS = ("host_id", "port_id", "vulnerability_id", "finding_id")


def _outs(db: Session, entries: list[JournalEntry]) -> list[JournalOut]:
    if not entries:
        return []
    names = author_names(db, {e.author_id for e in entries if e.author_id})
    rows = db.execute(
        select(JournalAttachment.id, JournalAttachment.entry_id, Attachment)
        .join(Attachment, Attachment.id == JournalAttachment.attachment_id)
        .where(JournalAttachment.entry_id.in_([e.id for e in entries]))
        .order_by(Attachment.created_at)
    ).all()
    by_entry: dict[uuid.UUID, list[JournalAttachmentOut]] = {}
    for ja_id, entry_id, att in rows:
        ft = file_type_for_mime(att.mime_type)
        by_entry.setdefault(entry_id, []).append(
            JournalAttachmentOut(
                id=ja_id,
                original_filename=att.original_filename,
                mime_type=att.mime_type,
                size_bytes=att.size_bytes,
                previewable=bool(ft and ft.inline),
            )
        )
    out = []
    for e in entries:
        data = JournalOut.model_validate(e)
        data.author_name = names.get(e.author_id) if e.author_id else None
        data.attachments = by_entry.get(e.id, [])
        out.append(data)
    return out


def _get(db: Session, ctx: ProjectContext, entry_id: uuid.UUID) -> JournalEntry:
    entry = db.scalar(
        select(JournalEntry).where(
            JournalEntry.id == entry_id, JournalEntry.project_id == ctx.project.id
        )
    )
    if entry is None:
        raise NotFoundError("journal.not_found")
    return entry


def _check_credential(db: Session, ctx: ProjectContext, credential_id: uuid.UUID | None) -> None:
    if credential_id is None:
        return
    found = db.scalar(
        select(Credential.id).where(
            Credential.id == credential_id, Credential.project_id == ctx.project.id
        )
    )
    if found is None:
        raise NotFoundError("credential.not_found")


def _apply_links(db: Session, ctx: ProjectContext, entry: JournalEntry, wanted: dict) -> None:
    resolved = links.resolve(
        db,
        ctx,
        host_id=wanted.get("host_id"),
        port_id=wanted.get("port_id"),
        vulnerability_id=wanted.get("vulnerability_id"),
        finding_id=wanted.get("finding_id"),
    )
    _check_credential(db, ctx, wanted.get("credential_id"))
    entry.host_id = resolved.host_id
    entry.port_id = resolved.port_id
    entry.service_id = resolved.service_id
    entry.vulnerability_id = resolved.vulnerability_id
    entry.finding_id = resolved.finding_id
    entry.target_label = resolved.target_label
    entry.port_label = resolved.port_label
    entry.credential_id = wanted.get("credential_id")


def list_entries(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None = None,
    host_id: uuid.UUID | None = None,
    port_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    vulnerability_id: uuid.UUID | None = None,
    finding_id: uuid.UUID | None = None,
    credential_id: uuid.UUID | None = None,
    category: str | None = None,
    tool: str | None = None,
    tag: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    order: Literal["asc", "desc"] = "desc",
) -> Page[JournalOut]:
    E = JournalEntry
    stmt = select(E).where(E.project_id == ctx.project.id)
    if q:
        like = f"%{escape_like(q)}%"
        stmt = stmt.where(
            or_(
                *(
                    col.ilike(like, escape="\\")
                    for col in (E.title, E.description, E.command, E.output, E.findings, E.tool)
                )
            )
        )
    for col, value in (
        (E.host_id, host_id),
        (E.port_id, port_id),
        (E.service_id, service_id),
        (E.vulnerability_id, vulnerability_id),
        (E.finding_id, finding_id),
        (E.credential_id, credential_id),
    ):
        if value is not None:
            stmt = stmt.where(col == value)
    if category:
        stmt = stmt.where(E.category == category)
    if tool:
        stmt = stmt.where(func.lower(E.tool) == tool.lower())
    if tag:
        # Tags are a JSON list; match the JSON-encoded string so "web" does not match "webapp".
        pattern = f"%{escape_like(json.dumps(tag))}%"
        stmt = stmt.where(cast(E.tags, String).ilike(pattern, escape="\\"))
    if date_from is not None:
        stmt = stmt.where(E.occurred_at >= as_aware(date_from))
    if date_to is not None:
        stmt = stmt.where(E.occurred_at <= as_aware(date_to))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    ordering = (E.occurred_at.asc(), E.id) if order == "asc" else (E.occurred_at.desc(), E.id)
    rows = db.scalars(stmt.order_by(*ordering).limit(page.limit).offset(page.offset)).all()
    return Page[JournalOut](
        items=_outs(db, list(rows)), total=total, limit=page.limit, offset=page.offset
    )


def categories(db: Session, ctx: ProjectContext) -> CategoriesOut:
    used = db.scalars(
        select(JournalEntry.category)
        .where(JournalEntry.project_id == ctx.project.id)
        .distinct()
        .order_by(JournalEntry.category)
    ).all()
    return CategoriesOut(
        builtin=list(BUILTIN_CATEGORIES), custom=[c for c in used if c not in BUILTIN_CATEGORIES]
    )


def get_entry(db: Session, ctx: ProjectContext, entry_id: uuid.UUID) -> JournalOut:
    return _outs(db, [_get(db, ctx, entry_id)])[0]


def _record(db: Session, ctx: ProjectContext, entry: JournalEntry, action: str) -> None:
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="journal",
        entity_id=entry.id,
        action=action,
        summary=entry.title,
    )


def create_entry(db: Session, ctx: ProjectContext, data: JournalCreate) -> JournalOut:
    entry = JournalEntry(
        project_id=ctx.project.id,
        author_id=ctx.user.id,
        title=data.title,
        description=data.description,
        occurred_at=data.occurred_at or utcnow(),
        category=data.category,
        tool=data.tool or None,
        command=data.command or None,
        output=data.output or None,
        findings=data.findings,
        tags=data.tags,
        in_report=data.in_report,
    )
    _apply_links(db, ctx, entry, data.model_dump())
    db.add(entry)
    db.flush()
    _record(db, ctx, entry, "created")
    return _outs(db, [entry])[0]


def update_entry(
    db: Session, ctx: ProjectContext, entry_id: uuid.UUID, data: JournalUpdate
) -> JournalOut:
    entry = _get(db, ctx, entry_id)
    sent = data.model_dump(exclude_unset=True)
    for field in (
        "title",
        "occurred_at",
        "category",
        "description",
        "findings",
        "tags",
        "in_report",
    ):
        if field in sent and sent[field] is not None:
            setattr(entry, field, sent[field])
    for field in ("tool", "command", "output"):
        if field in sent:
            setattr(entry, field, sent[field] or None)
    if any(f in sent for f in (*LINK_FIELDS, "credential_id")):
        current = {f: getattr(entry, f) for f in (*LINK_FIELDS, "credential_id")}
        if "vulnerability_id" in sent and "host_id" not in sent and "port_id" not in sent:
            # a new vulnerability brings its own host and port; the old ones would contradict it
            current["host_id"] = current["port_id"] = None
        _apply_links(db, ctx, entry, {**current, **sent})
    db.flush()
    _record(db, ctx, entry, "updated")
    return _outs(db, [entry])[0]


def _drop_attachment(db: Session, ja: JournalAttachment, root: Path) -> None:
    attachment = evidence_repo.get_attachment(db, ja.attachment_id)
    db.delete(ja)
    if attachment is not None:
        db.flush()  # journal_attachments references the attachment (RESTRICT): remove it first
        storage.schedule_delete(
            db, storage.file_path(root, attachment.project_id, attachment.storage_key)
        )
        db.delete(attachment)


def delete_entry(db: Session, ctx: ProjectContext, settings: Settings, entry_id: uuid.UUID) -> None:
    entry = _get(db, ctx, entry_id)
    _record(db, ctx, entry, "deleted")
    for ja in db.scalars(select(JournalAttachment).where(JournalAttachment.entry_id == entry.id)):
        _drop_attachment(db, ja, settings.attachments_dir)
    db.flush()
    db.delete(entry)


# --- attachments ----------------------------------------------------------------------------


def add_attachment(
    db: Session,
    ctx: ProjectContext,
    settings: Settings,
    entry_id: uuid.UUID,
    *,
    source: BinaryIO,
    filename: str | None,
) -> JournalOut:
    entry = _get(db, ctx, entry_id)
    stored = store_upload(
        source,
        filename,
        storage.project_dir(settings.attachments_dir, ctx.project.id),
        max_bytes=settings.max_upload_mb * 1024 * 1024,
    )
    storage.track_created(db, stored.path)  # removed again if this transaction rolls back
    attachment = Attachment(
        project_id=ctx.project.id,
        storage_key=stored.storage_key,
        original_filename=stored.original_filename,
        mime_type=stored.mime_type,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        uploaded_by=ctx.user.id,
    )
    db.add(attachment)
    db.flush()
    db.add(JournalAttachment(entry_id=entry.id, attachment_id=attachment.id))
    db.flush()
    _record(db, ctx, entry, "updated")
    return _outs(db, [entry])[0]


def _get_attachment(
    db: Session, ctx: ProjectContext, entry_id: uuid.UUID, ja_id: uuid.UUID
) -> JournalAttachment:
    _get(db, ctx, entry_id)
    ja = db.scalar(
        select(JournalAttachment).where(
            JournalAttachment.id == ja_id, JournalAttachment.entry_id == entry_id
        )
    )
    if ja is None:
        raise NotFoundError("attachment.not_found")
    return ja


def delete_attachment(
    db: Session, ctx: ProjectContext, settings: Settings, entry_id: uuid.UUID, ja_id: uuid.UUID
) -> None:
    ja = _get_attachment(db, ctx, entry_id, ja_id)
    _drop_attachment(db, ja, settings.attachments_dir)


def attachment_for_download(
    db: Session, ctx: ProjectContext, settings: Settings, entry_id: uuid.UUID, ja_id: uuid.UUID
) -> tuple[Attachment, Path]:
    ja = _get_attachment(db, ctx, entry_id, ja_id)
    attachment = evidence_repo.get_attachment(db, ja.attachment_id)
    if attachment is None or attachment.project_id != ctx.project.id:
        raise NotFoundError("attachment.not_found")
    path = storage.file_path(settings.attachments_dir, ctx.project.id, attachment.storage_key)
    if not path.is_file():
        raise NotFoundError("attachment.not_found")
    return attachment, path
