from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from app.core.deps import DbSession
from app.modules.flags import service
from app.modules.flags.schemas import FlagCreate, FlagOut, FlagUpdate
from app.modules.projects.deps import ProjectEditor, ProjectReader

router = APIRouter(prefix="/projects/{project_id}/flags", tags=["flags"])


@router.get("", response_model=list[FlagOut])
def list_flags(access: ProjectReader, db: DbSession) -> list[FlagOut]:
    return service.list_flags(db, access)


@router.post("", response_model=FlagOut, status_code=status.HTTP_201_CREATED)
def create_flag(data: FlagCreate, access: ProjectEditor, db: DbSession) -> FlagOut:
    return service.create_flag(db, access, data)


@router.patch("/{flag_id}", response_model=FlagOut)
def update_flag(
    flag_id: uuid.UUID, data: FlagUpdate, access: ProjectEditor, db: DbSession
) -> FlagOut:
    return service.update_flag(db, access, flag_id, data)


@router.delete("/{flag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_flag(flag_id: uuid.UUID, access: ProjectEditor, db: DbSession) -> None:
    service.delete_flag(db, access, flag_id)
