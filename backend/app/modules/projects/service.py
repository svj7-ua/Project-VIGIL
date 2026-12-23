"""Project business logic, including the authorisation rule used by every nested route."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import Settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationFailedError
from app.modules.activity import service as activity
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.projects import repository as repo
from app.modules.projects.models import Project, ProjectMember
from app.modules.projects.schemas import ProjectCreate, ProjectOut, ProjectUpdate
from app.shared.enums import ProjectRole, ProjectStatus

_RANK = {ProjectRole.VIEWER: 0, ProjectRole.EDITOR: 1, ProjectRole.OWNER: 2}

_UPDATABLE = (
    "name",
    "description",
    "client",
    "start_date",
    "end_date",
    "status",
    "general_notes",
    "is_ctf",
    "ctf_platform",
    "ctf_difficulty",
    "ctf_os",
    "ctf_author",
    "synopsis",
    "skills_required",
    "skills_learned",
)


@dataclass(frozen=True)
class ProjectContext:
    """A project the current user may access, with their role and identity."""

    project: Project
    role: ProjectRole
    user: User


def get_access(
    db: Session, user: User, project_id: uuid.UUID, min_role: ProjectRole
) -> ProjectContext:
    """The single authorisation check for ``/projects/{project_id}/...`` routes.

    A project the user is not a member of is reported as 404 (not 403) so ids cannot be
    probed. A member with too low a role gets 403.
    """
    found = repo.get_with_membership(db, user.id, project_id)
    if found is None:
        raise NotFoundError("project.not_found")
    project, member = found
    if _RANK[member.role] < _RANK[min_role]:
        raise ForbiddenError("project.insufficient_role")
    return ProjectContext(project, member.role, user)


def to_out(project: Project, role: ProjectRole) -> ProjectOut:
    data = {name: getattr(project, name) for name in ProjectOut.model_fields if name != "role"}
    return ProjectOut(**data, role=role)


def list_projects(
    db: Session, user: User, *, status: ProjectStatus | None, q: str | None
) -> list[ProjectOut]:
    return [to_out(p, m.role) for p, m in repo.list_for_user(db, user.id, status=status, q=q)]


_OPTIONAL_TEXT = ("ctf_platform", "ctf_os", "ctf_author")


def _blank_to_none(fields: dict) -> dict:
    """Optional CTF text left empty is stored as NULL, whatever the client sent."""
    for name in _OPTIONAL_TEXT:
        if name in fields and not fields[name]:
            fields[name] = None
    return fields


def create_project(db: Session, user: User, data: ProjectCreate) -> ProjectOut:
    project = Project(**_blank_to_none(data.model_dump()), created_by=user.id)
    repo.add(db, project)
    repo.add_member(
        db, ProjectMember(project_id=project.id, user_id=user.id, role=ProjectRole.OWNER)
    )
    activity.record(
        db,
        project_id=project.id,
        user_id=user.id,
        entity_type="project",
        entity_id=project.id,
        action="created",
        summary=project.name,
    )
    return to_out(project, ProjectRole.OWNER)


def update_project(db: Session, ctx: ProjectContext, data: ProjectUpdate) -> ProjectOut:
    project = ctx.project
    fields = data.model_dump(exclude_unset=True)
    # name/start_date/status are NOT NULL: an explicit null is ignored rather than failing in SQL.
    for required in (
        "name",
        "start_date",
        "status",
        "description",
        "general_notes",
        "is_ctf",
        "synopsis",
        "skills_required",
        "skills_learned",
    ):
        if fields.get(required, 0) is None:
            del fields[required]

    _blank_to_none(fields)

    archived = project.status == ProjectStatus.ARCHIVED
    if archived and set(fields) - {"status"}:
        raise ForbiddenError("project.archived")  # read-only: only the status may change

    start = fields.get("start_date", project.start_date)
    end = fields.get("end_date", project.end_date)
    if end is not None and end < start:
        raise ValidationFailedError("project.end_before_start")

    old = {k: getattr(project, k) for k in _UPDATABLE}
    for key, value in fields.items():
        setattr(project, key, value)
    _track_archive(project, old["status"])
    changes = activity.diff(old, {k: getattr(project, k) for k in fields})
    if changes:
        before, after = changes.get("status", [None, None])
        action = (
            "archived"
            if after == "archived"
            else "unarchived"
            if before == "archived"
            else "updated"
        )
        activity.record(
            db,
            project_id=project.id,
            user_id=ctx.user.id,
            entity_type="project",
            entity_id=project.id,
            action=action,
            summary=project.name,
            changes=changes,
        )
    db.flush()
    return to_out(project, ctx.role)


def _track_archive(project: Project, previous: ProjectStatus) -> None:
    """Remember the status before archiving; forget it once the project leaves the archive."""
    if project.status == ProjectStatus.ARCHIVED and previous != ProjectStatus.ARCHIVED:
        project.status_before_archive = previous.value
    elif project.status != ProjectStatus.ARCHIVED:
        project.status_before_archive = None


def unarchive_project(db: Session, ctx: ProjectContext) -> ProjectOut:
    project = ctx.project
    if project.status != ProjectStatus.ARCHIVED:
        raise ConflictError("project.not_archived")
    back = ProjectStatus(project.status_before_archive or ProjectStatus.ACTIVE.value)
    if back == ProjectStatus.ARCHIVED:  # defensive: never "restore" to the archive itself
        back = ProjectStatus.ACTIVE
    project.status = back
    project.status_before_archive = None
    activity.record(
        db,
        project_id=project.id,
        user_id=ctx.user.id,
        entity_type="project",
        entity_id=project.id,
        action="unarchived",
        summary=project.name,
        changes={"status": [ProjectStatus.ARCHIVED.value, back.value]},
    )
    db.flush()
    return to_out(project, ctx.role)


def delete_project(
    db: Session,
    ctx: ProjectContext,
    settings: Settings,
    *,
    ip: str | None,
    ua: str | None,
) -> None:
    """Hard delete (cascades to everything in the project). Owner only; audited."""
    audit.log(
        db,
        "project.deleted",
        user_id=ctx.user.id,
        ip_address=ip,
        user_agent=ua,
        project_id=str(ctx.project.id),
        name=ctx.project.name,
    )
    # The rows cascade; the files do not: remove the project's folder once the delete commits.
    storage.schedule_delete(db, storage.project_dir(settings.attachments_dir, ctx.project.id))
    repo.delete(db, ctx.project)
