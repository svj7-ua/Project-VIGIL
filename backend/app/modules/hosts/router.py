from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import AppSettings, DbSession
from app.modules.hosts import service
from app.modules.hosts.schemas import HostCreate, HostOut, HostUpdate, TagOut
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.shared.enums import HostStatus
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}", tags=["hosts"])


@router.get("/hosts", response_model=Page[HostOut])
def list_hosts(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    status_: Annotated[HostStatus | None, Query(alias="status")] = None,
    tag: Annotated[str | None, Query(max_length=64)] = None,
    target_id: uuid.UUID | None = None,
    parent_host_id: uuid.UUID | None = None,
) -> Page[HostOut]:
    return service.list_hosts(
        db,
        access,
        page,
        q=q,
        status=status_,
        tag=tag,
        target_id=target_id,
        parent_host_id=parent_host_id,
    )


@router.post("/hosts", response_model=HostOut, status_code=status.HTTP_201_CREATED)
def create_host(data: HostCreate, access: ProjectEditor, db: DbSession) -> HostOut:
    host = service.create_host(db, access, data)
    return service.to_out(db, [host])[0]


@router.get("/hosts/{host_id}", response_model=HostOut)
def get_host(host_id: uuid.UUID, access: ProjectReader, db: DbSession) -> HostOut:
    return service.to_out(db, [service.get_host(db, access, host_id)])[0]


@router.patch("/hosts/{host_id}", response_model=HostOut)
def update_host(
    host_id: uuid.UUID, data: HostUpdate, access: ProjectEditor, db: DbSession
) -> HostOut:
    host = service.update_host(db, access, host_id, data)
    return service.to_out(db, [host])[0]


@router.delete("/hosts/{host_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_host(
    host_id: uuid.UUID, access: ProjectEditor, db: DbSession, settings: AppSettings
) -> None:
    service.delete_host(db, access, settings, host_id)


@router.get("/tags", response_model=list[TagOut])
def list_tags(access: ProjectReader, db: DbSession) -> list[TagOut]:
    return service.list_tags(db, access)
