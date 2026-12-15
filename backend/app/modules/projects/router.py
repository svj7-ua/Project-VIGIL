from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.core.deps import AppSettings, CurrentAuth, DbSession, client_info
from app.modules.projects import service
from app.modules.projects.deps import ProjectOwner, ProjectReader, ProjectStatusEditor
from app.modules.projects.schemas import ProjectCreate, ProjectOut, ProjectUpdate
from app.shared.enums import ProjectStatus

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects(
    ctx: CurrentAuth,
    db: DbSession,
    status_: Annotated[ProjectStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> list[ProjectOut]:
    return service.list_projects(db, ctx.user, status=status_, q=q)


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, ctx: CurrentAuth, db: DbSession) -> ProjectOut:
    return service.create_project(db, ctx.user, data)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(access: ProjectReader) -> ProjectOut:
    return service.to_out(access.project, access.role)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(data: ProjectUpdate, access: ProjectStatusEditor, db: DbSession) -> ProjectOut:
    return service.update_project(db, access, data)


@router.post("/{project_id}/unarchive", response_model=ProjectOut)
def unarchive_project(access: ProjectStatusEditor, db: DbSession) -> ProjectOut:
    """Take an archived project out of the archive, back to the status it had before."""
    return service.unarchive_project(db, access)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    request: Request, access: ProjectOwner, db: DbSession, settings: AppSettings
) -> None:
    ip, ua = client_info(request)
    service.delete_project(db, access, settings, ip=ip, ua=ua)
