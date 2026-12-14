from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import AppSettings, DbSession
from app.modules.findings import service
from app.modules.findings.repository import Sort
from app.modules.findings.schemas import FindingCreate, FindingOut, FindingUpdate
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.shared.enums import FindingStatus, Severity
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}/findings", tags=["findings"])


@router.get("", response_model=Page[FindingOut])
def list_findings(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    severity: Severity | None = None,
    status: FindingStatus | None = None,
    host_id: uuid.UUID | None = None,
    vulnerability_id: uuid.UUID | None = None,
    sort: Sort = "severity",
) -> Page[FindingOut]:
    return service.list_findings(
        db,
        access,
        page,
        q=q,
        severity=severity,
        status=status,
        host_id=host_id,
        vulnerability_id=vulnerability_id,
        sort=sort,
    )


@router.post("", response_model=FindingOut, status_code=status.HTTP_201_CREATED)
def create_finding(data: FindingCreate, access: ProjectEditor, db: DbSession) -> FindingOut:
    return service.create_finding(db, access, data)


@router.get("/{finding_id}", response_model=FindingOut)
def get_finding(finding_id: uuid.UUID, access: ProjectReader, db: DbSession) -> FindingOut:
    return service.detail(db, access, finding_id)


@router.patch("/{finding_id}", response_model=FindingOut)
def update_finding(
    finding_id: uuid.UUID, data: FindingUpdate, access: ProjectEditor, db: DbSession
) -> FindingOut:
    return service.update_finding(db, access, finding_id, data)


@router.delete("/{finding_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_finding(
    finding_id: uuid.UUID, access: ProjectEditor, db: DbSession, settings: AppSettings
) -> None:
    service.delete_finding(db, access, settings, finding_id)
