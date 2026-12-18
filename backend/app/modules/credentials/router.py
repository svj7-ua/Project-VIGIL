from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession
from app.modules.credentials import service
from app.modules.credentials.schemas import CredentialCreate, CredentialOut, CredentialUpdate
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}/credentials", tags=["credentials"])


@router.get("", response_model=Page[CredentialOut])
def list_credentials(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    host_id: uuid.UUID | None = None,
    port_id: uuid.UUID | None = None,
    kind: Annotated[str | None, Query(max_length=16)] = None,
    validated: bool | None = None,
) -> Page[CredentialOut]:
    return service.list_credentials(
        db, access, page, q=q, host_id=host_id, port_id=port_id, kind=kind, validated=validated
    )


@router.post("", response_model=CredentialOut, status_code=status.HTTP_201_CREATED)
def create_credential(
    data: CredentialCreate, access: ProjectEditor, db: DbSession
) -> CredentialOut:
    return service.create_credential(db, access, data)


@router.patch("/{credential_id}", response_model=CredentialOut)
def update_credential(
    credential_id: uuid.UUID, data: CredentialUpdate, access: ProjectEditor, db: DbSession
) -> CredentialOut:
    return service.update_credential(db, access, credential_id, data)


@router.delete("/{credential_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_credential(credential_id: uuid.UUID, access: ProjectEditor, db: DbSession) -> None:
    service.delete_credential(db, access, credential_id)
