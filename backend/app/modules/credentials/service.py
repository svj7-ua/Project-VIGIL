"""Credentials found during an assessment. Secrets never go into the activity log."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationFailedError
from app.modules.activity import service as activity
from app.modules.credentials.models import Credential
from app.modules.credentials.schemas import CredentialCreate, CredentialOut, CredentialUpdate
from app.modules.journal import links
from app.modules.projects.service import ProjectContext
from app.shared.pagination import Page, PageParams
from app.shared.persistence import escape_like


def _get(db: Session, ctx: ProjectContext, credential_id: uuid.UUID) -> Credential:
    cred = db.scalar(
        select(Credential).where(
            Credential.id == credential_id, Credential.project_id == ctx.project.id
        )
    )
    if cred is None:
        raise NotFoundError("credential.not_found")
    return cred


def _apply_links(
    db: Session, ctx: ProjectContext, cred: Credential, host_id: uuid.UUID | None, port_id
) -> None:
    resolved = links.resolve(db, ctx, host_id=host_id, port_id=port_id)
    cred.host_id = resolved.host_id
    cred.port_id = resolved.port_id
    cred.target_label = resolved.target_label
    cred.port_label = resolved.port_label


def _record(db: Session, ctx: ProjectContext, cred: Credential, action: str) -> None:
    where = f" @ {cred.target_label}" if cred.target_label else ""
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="credential",
        entity_id=cred.id,
        action=action,
        summary=f"{cred.username or cred.kind}{where}",
    )


def list_credentials(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None = None,
    host_id: uuid.UUID | None = None,
    port_id: uuid.UUID | None = None,
    kind: str | None = None,
    validated: bool | None = None,
) -> Page[CredentialOut]:
    C = Credential
    stmt = select(C).where(C.project_id == ctx.project.id)
    if q:
        like = f"%{escape_like(q)}%"
        stmt = stmt.where(
            or_(
                *(
                    col.ilike(like, escape="\\")
                    for col in (C.username, C.source, C.notes, C.hash_type)
                )
            )
        )
    if host_id is not None:
        stmt = stmt.where(C.host_id == host_id)
    if port_id is not None:
        stmt = stmt.where(C.port_id == port_id)
    if kind:
        stmt = stmt.where(C.kind == kind)
    if validated is not None:
        stmt = stmt.where(C.validated == validated)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(C.created_at.desc(), C.id).limit(page.limit).offset(page.offset)
    ).all()
    return Page[CredentialOut](
        items=[CredentialOut.model_validate(r) for r in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


def create_credential(db: Session, ctx: ProjectContext, data: CredentialCreate) -> CredentialOut:
    if not data.username and not data.secret:
        raise ValidationFailedError("credential.empty")
    cred = Credential(
        project_id=ctx.project.id,
        username=data.username,
        secret=data.secret,
        kind=data.kind,
        hash_type=data.hash_type or None,
        source=data.source,
        notes=data.notes,
        validated=data.validated,
    )
    _apply_links(db, ctx, cred, data.host_id, data.port_id)
    db.add(cred)
    db.flush()
    _record(db, ctx, cred, "created")
    return CredentialOut.model_validate(cred)


def update_credential(
    db: Session, ctx: ProjectContext, credential_id: uuid.UUID, data: CredentialUpdate
) -> CredentialOut:
    cred = _get(db, ctx, credential_id)
    sent = data.model_dump(exclude_unset=True)
    for field in ("username", "secret", "kind", "source", "notes", "validated"):
        if field in sent and sent[field] is not None:
            setattr(cred, field, sent[field])
    if "hash_type" in sent:
        cred.hash_type = sent["hash_type"] or None
    if "host_id" in sent or "port_id" in sent:
        _apply_links(
            db,
            ctx,
            cred,
            sent.get("host_id", cred.host_id),
            # moving to another host without naming a port drops the old port
            sent.get("port_id", None if "host_id" in sent else cred.port_id),
        )
    if not cred.username and not cred.secret:
        raise ValidationFailedError("credential.empty")
    db.flush()
    _record(db, ctx, cred, "updated")
    return CredentialOut.model_validate(cred)


def delete_credential(db: Session, ctx: ProjectContext, credential_id: uuid.UUID) -> None:
    cred = _get(db, ctx, credential_id)
    _record(db, ctx, cred, "deleted")
    db.delete(cred)
