from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.modules.targets import service
from app.modules.targets.schemas import TargetCreate, TargetOut, TargetUpdate
from app.shared.enums import TargetType
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}/targets", tags=["targets"])


@router.get("", response_model=Page[TargetOut])
def list_targets(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    type_: Annotated[TargetType | None, Query(alias="type")] = None,
    in_scope: bool | None = None,
) -> Page[TargetOut]:
    return service.list_targets(db, access, page, q=q, type_=type_, in_scope=in_scope)


@router.post("", response_model=TargetOut, status_code=status.HTTP_201_CREATED)
def create_target(data: TargetCreate, access: ProjectEditor, db: DbSession) -> TargetOut:
    return TargetOut.model_validate(service.create_target(db, access, data))


@router.get("/{target_id}", response_model=TargetOut)
def get_target(target_id: uuid.UUID, access: ProjectReader, db: DbSession) -> TargetOut:
    return TargetOut.model_validate(service.get_target(db, access, target_id))


@router.patch("/{target_id}", response_model=TargetOut)
def update_target(
    target_id: uuid.UUID, data: TargetUpdate, access: ProjectEditor, db: DbSession
) -> TargetOut:
    return TargetOut.model_validate(service.update_target(db, access, target_id, data))


@router.delete("/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_target(target_id: uuid.UUID, access: ProjectEditor, db: DbSession) -> None:
    service.delete_target(db, access, target_id)
