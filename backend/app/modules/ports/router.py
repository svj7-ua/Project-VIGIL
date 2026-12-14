from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession
from app.modules.ports import service
from app.modules.ports.schemas import (
    ObservationOut,
    PortCreate,
    PortOut,
    PortUpdate,
    ProjectPortOut,
)
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.shared.enums import PortProtocol, PortState
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}", tags=["ports"])


@router.get("/ports", response_model=Page[ProjectPortOut])
def list_project_ports(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    state: PortState | None = None,
    protocol: PortProtocol | None = None,
    host_id: uuid.UUID | None = None,
    outdated: bool | None = None,
    misconfigured: bool | None = None,
) -> Page[ProjectPortOut]:
    return service.list_for_project(
        db,
        access,
        page,
        q=q,
        state=state,
        protocol=protocol,
        host_id=host_id,
        outdated=outdated,
        misconfigured=misconfigured,
    )


@router.get("/hosts/{host_id}/ports", response_model=list[PortOut])
def list_host_ports(host_id: uuid.UUID, access: ProjectReader, db: DbSession) -> list[PortOut]:
    return service.list_for_host(db, access, host_id)


@router.post("/hosts/{host_id}/ports", response_model=PortOut, status_code=status.HTTP_201_CREATED)
def create_port(
    host_id: uuid.UUID, data: PortCreate, access: ProjectEditor, db: DbSession
) -> PortOut:
    return service.create_port(db, access, host_id, data)


@router.get("/ports/{port_id}", response_model=PortOut)
def get_port(port_id: uuid.UUID, access: ProjectReader, db: DbSession) -> PortOut:
    return service.port_detail(db, access, port_id)


@router.patch("/ports/{port_id}", response_model=PortOut)
def update_port(
    port_id: uuid.UUID, data: PortUpdate, access: ProjectEditor, db: DbSession
) -> PortOut:
    return service.update_port(db, access, port_id, data)


@router.delete("/ports/{port_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_port(port_id: uuid.UUID, access: ProjectEditor, db: DbSession) -> None:
    service.delete_port(db, access, port_id)


@router.get("/ports/{port_id}/observations", response_model=Page[ObservationOut])
def port_history(
    port_id: uuid.UUID,
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
) -> Page[ObservationOut]:
    return service.history(db, access, port_id, page)
