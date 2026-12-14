"""Data access for projects and membership."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.projects.models import Project, ProjectMember
from app.shared.enums import ProjectStatus
from app.shared.persistence import escape_like


def list_for_user(
    db: Session, user_id: uuid.UUID, *, status: ProjectStatus | None = None, q: str | None = None
) -> list[tuple[Project, ProjectMember]]:
    stmt = (
        select(Project, ProjectMember)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user_id)
        .order_by(Project.updated_at.desc())
    )
    if status is not None:
        stmt = stmt.where(Project.status == status)
    if q:
        stmt = stmt.where(Project.name.ilike(f"%{escape_like(q)}%", escape="\\"))
    return [(p, m) for p, m in db.execute(stmt).all()]


def get_with_membership(
    db: Session, user_id: uuid.UUID, project_id: uuid.UUID
) -> tuple[Project, ProjectMember] | None:
    row = db.execute(
        select(Project, ProjectMember)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(Project.id == project_id, ProjectMember.user_id == user_id)
    ).first()
    return (row[0], row[1]) if row else None


def add(db: Session, project: Project) -> None:
    db.add(project)
    db.flush()


def add_member(db: Session, member: ProjectMember) -> None:
    db.add(member)


def delete(db: Session, project: Project) -> None:
    db.delete(project)
