from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.findings.models import Attachment, Evidence


def get(db: Session, project_id: uuid.UUID, evidence_id: uuid.UUID) -> Evidence | None:
    return db.scalar(
        select(Evidence).where(Evidence.id == evidence_id, Evidence.project_id == project_id)
    )


def list_for_parent(
    db: Session,
    project_id: uuid.UUID,
    *,
    finding_id: uuid.UUID | None = None,
    vulnerability_id: uuid.UUID | None = None,
) -> list[Evidence]:
    stmt = select(Evidence).where(Evidence.project_id == project_id)
    if finding_id is not None:
        stmt = stmt.where(Evidence.finding_id == finding_id)
    if vulnerability_id is not None:
        stmt = stmt.where(Evidence.vulnerability_id == vulnerability_id)
    return list(db.scalars(stmt.order_by(Evidence.created_at, Evidence.id)))


def attachments_by_id(db: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, Attachment]:
    if not ids:
        return {}
    return {a.id: a for a in db.scalars(select(Attachment).where(Attachment.id.in_(ids)))}


def get_attachment(db: Session, attachment_id: uuid.UUID) -> Attachment | None:
    return db.get(Attachment, attachment_id)
