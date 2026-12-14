"""Evidence for findings and vulnerabilities: text snippets and uploaded files."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import BinaryIO

from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationFailedError
from app.core.uploads import file_type_for_mime, store_upload
from app.modules.activity import service as activity
from app.modules.evidence import repository as repo
from app.modules.evidence.schemas import (
    AttachmentOut,
    EvidenceOut,
    EvidenceUpdate,
    TextEvidenceCreate,
)
from app.modules.findings import repository as findings_repo
from app.modules.findings.models import Attachment, Evidence
from app.modules.projects.service import ProjectContext
from app.modules.vulnerabilities import repository as vulns_repo
from app.shared.enums import EvidenceKind

Parent = tuple[str, uuid.UUID]  # ("finding" | "vulnerability", id)


def _parent_label(db: Session, ctx: ProjectContext, parent: Parent) -> str:
    kind, pid = parent
    if kind == "finding":
        found = findings_repo.get(db, ctx.project.id, pid)
        if found is None:
            raise NotFoundError("finding.not_found")
        return found.title
    vuln = vulns_repo.get(db, ctx.project.id, pid)
    if vuln is None:
        raise NotFoundError("vulnerability.not_found")
    return vuln.title


def _out(ev: Evidence, attachments: dict[uuid.UUID, Attachment]) -> EvidenceOut:
    out = EvidenceOut.model_validate(ev)
    att = attachments.get(ev.attachment_id) if ev.attachment_id else None
    if att is not None:
        ft = file_type_for_mime(att.mime_type)
        out.attachment = AttachmentOut.model_validate(att)
        out.attachment.previewable = bool(ft and ft.inline)
    return out


def _outs(db: Session, items: list[Evidence]) -> list[EvidenceOut]:
    atts = repo.attachments_by_id(db, {e.attachment_id for e in items if e.attachment_id})
    return [_out(e, atts) for e in items]


def _parent_kwargs(parent: Parent) -> dict[str, uuid.UUID]:
    kind, pid = parent
    return {"finding_id": pid} if kind == "finding" else {"vulnerability_id": pid}


def list_for_parent(db: Session, ctx: ProjectContext, parent: Parent) -> list[EvidenceOut]:
    _parent_label(db, ctx, parent)
    return _outs(db, repo.list_for_parent(db, ctx.project.id, **_parent_kwargs(parent)))


def _record(db: Session, ctx: ProjectContext, ev: Evidence, action: str, label: str) -> None:
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="evidence",
        entity_id=ev.id,
        action=action,
        summary=f"{ev.title} — {label}",
        changes={"kind": [None, ev.kind.value]} if action == "created" else {},
    )


def create_text(
    db: Session, ctx: ProjectContext, parent: Parent, data: TextEvidenceCreate
) -> EvidenceOut:
    label = _parent_label(db, ctx, parent)
    ev = Evidence(
        project_id=ctx.project.id,
        kind=EvidenceKind.TEXT,
        title=data.title,
        content=data.content,
        **_parent_kwargs(parent),
    )
    db.add(ev)
    db.flush()
    _record(db, ctx, ev, "created", label)
    return _outs(db, [ev])[0]


def create_file(
    db: Session,
    ctx: ProjectContext,
    settings: Settings,
    parent: Parent,
    *,
    title: str,
    source: BinaryIO,
    filename: str | None,
) -> EvidenceOut:
    label = _parent_label(db, ctx, parent)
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
    ev = Evidence(
        project_id=ctx.project.id,
        kind=stored.kind,
        title=title,
        attachment_id=attachment.id,
        **_parent_kwargs(parent),
    )
    db.add(ev)
    db.flush()
    _record(db, ctx, ev, "created", label)
    return _outs(db, [ev])[0]


def get_evidence(db: Session, ctx: ProjectContext, evidence_id: uuid.UUID) -> Evidence:
    ev = repo.get(db, ctx.project.id, evidence_id)
    if ev is None:
        raise NotFoundError("evidence.not_found")
    return ev


def update(
    db: Session, ctx: ProjectContext, evidence_id: uuid.UUID, data: EvidenceUpdate
) -> EvidenceOut:
    ev = get_evidence(db, ctx, evidence_id)
    if data.content is not None:
        if ev.kind is not EvidenceKind.TEXT:
            raise ValidationFailedError("evidence.not_text")
        ev.content = data.content
    if data.title is not None:
        ev.title = data.title
    db.flush()
    _record(db, ctx, ev, "updated", ev.title)
    return _outs(db, [ev])[0]


def _drop(db: Session, ev: Evidence, root: Path) -> None:
    """Delete the evidence row, its attachment row and (after commit) the file."""
    attachment = repo.get_attachment(db, ev.attachment_id) if ev.attachment_id else None
    db.delete(ev)
    if attachment is not None:
        db.flush()  # the evidence row references the attachment (RESTRICT): remove it first
        storage.schedule_delete(
            db, storage.file_path(root, attachment.project_id, attachment.storage_key)
        )
        db.delete(attachment)


def delete(db: Session, ctx: ProjectContext, evidence_id: uuid.UUID, settings: Settings) -> None:
    ev = get_evidence(db, ctx, evidence_id)
    _record(db, ctx, ev, "deleted", ev.title)
    _drop(db, ev, settings.attachments_dir)


def purge_for_parent(db: Session, ctx: ProjectContext, settings: Settings, parent: Parent) -> None:
    """Remove every evidence (and file) of a finding/vulnerability that is being deleted.

    The database would cascade the evidence rows but not their attachments or files.
    """
    for ev in repo.list_for_parent(db, ctx.project.id, **_parent_kwargs(parent)):
        _drop(db, ev, settings.attachments_dir)
    db.flush()


def purge_for_vulnerabilities(
    db: Session, ctx: ProjectContext, settings: Settings, vulnerability_ids: list[uuid.UUID]
) -> None:
    """Same as ``purge_for_parent`` for vulnerabilities that a cascade is about to delete."""
    for vid in vulnerability_ids:
        purge_for_parent(db, ctx, settings, ("vulnerability", vid))


def attachment_for_download(
    db: Session, ctx: ProjectContext, settings: Settings, evidence_id: uuid.UUID
) -> tuple[Attachment, Path]:
    ev = get_evidence(db, ctx, evidence_id)
    attachment = repo.get_attachment(db, ev.attachment_id) if ev.attachment_id else None
    if attachment is None or attachment.project_id != ctx.project.id:
        raise NotFoundError("attachment.not_found")
    path = storage.file_path(settings.attachments_dir, ctx.project.id, attachment.storage_key)
    if not path.is_file():
        raise NotFoundError("attachment.not_found")
    return attachment, path
