from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import AppSettings, DbSession
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.modules.vulnerabilities import service
from app.modules.vulnerabilities.repository import Sort
from app.modules.vulnerabilities.schemas import (
    VulnerabilityCreate,
    VulnerabilityOut,
    VulnerabilityUpdate,
)
from app.shared.enums import Severity, VulnerabilityStatus
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}/vulnerabilities", tags=["vulnerabilities"])


@router.get("", response_model=Page[VulnerabilityOut])
def list_vulnerabilities(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    severity: Severity | None = None,
    status: VulnerabilityStatus | None = None,
    host_id: uuid.UUID | None = None,
    port_id: uuid.UUID | None = None,
    cve: Annotated[str | None, Query(max_length=32)] = None,
    active: bool = False,
    sort: Sort = "severity",
) -> Page[VulnerabilityOut]:
    return service.list_vulnerabilities(
        db,
        access,
        page,
        q=q,
        severity=severity,
        status=status,
        active=active,
        host_id=host_id,
        port_id=port_id,
        cve=cve,
        sort=sort,
    )


@router.post("", response_model=VulnerabilityOut, status_code=status.HTTP_201_CREATED)
def create_vulnerability(
    data: VulnerabilityCreate, access: ProjectEditor, db: DbSession
) -> VulnerabilityOut:
    return service.create_vulnerability(db, access, data)


@router.get("/{vuln_id}", response_model=VulnerabilityOut)
def get_vulnerability(vuln_id: uuid.UUID, access: ProjectReader, db: DbSession) -> VulnerabilityOut:
    return service.detail(db, access, vuln_id)


@router.patch("/{vuln_id}", response_model=VulnerabilityOut)
def update_vulnerability(
    vuln_id: uuid.UUID, data: VulnerabilityUpdate, access: ProjectEditor, db: DbSession
) -> VulnerabilityOut:
    return service.update_vulnerability(db, access, vuln_id, data)


@router.delete("/{vuln_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vulnerability(
    vuln_id: uuid.UUID, access: ProjectEditor, db: DbSession, settings: AppSettings
) -> None:
    service.delete_vulnerability(db, access, settings, vuln_id)
