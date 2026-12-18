from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession
from app.modules.commands import service
from app.modules.commands.schemas import CommandCreate, CommandOut, CommandUpdate
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}/commands", tags=["commands"])


@router.get("", response_model=Page[CommandOut])
def list_commands(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    tool: Annotated[str | None, Query(max_length=128)] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    tag: Annotated[str | None, Query(max_length=40)] = None,
) -> Page[CommandOut]:
    return service.list_commands(db, access, page, q=q, tool=tool, category=category, tag=tag)


@router.post("", response_model=CommandOut, status_code=status.HTTP_201_CREATED)
def create_command(data: CommandCreate, access: ProjectEditor, db: DbSession) -> CommandOut:
    return service.create_command(db, access, data)


@router.patch("/{command_id}", response_model=CommandOut)
def update_command(
    command_id: uuid.UUID, data: CommandUpdate, access: ProjectEditor, db: DbSession
) -> CommandOut:
    return service.update_command(db, access, command_id, data)


@router.delete("/{command_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_command(command_id: uuid.UUID, access: ProjectEditor, db: DbSession) -> None:
    service.delete_command(db, access, command_id)
