from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession
from app.modules.notes import service
from app.modules.notes.schemas import NoteCreate, NoteOut, NoteUpdate
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}/notes", tags=["notes"])


@router.get("", response_model=Page[NoteOut])
def list_notes(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    host_id: uuid.UUID | None = None,
    port_id: uuid.UUID | None = None,
    vulnerability_id: uuid.UUID | None = None,
    finding_id: uuid.UUID | None = None,
    project_level: bool = False,
) -> Page[NoteOut]:
    return service.list_notes(
        db,
        access,
        page,
        q=q,
        host_id=host_id,
        port_id=port_id,
        vulnerability_id=vulnerability_id,
        finding_id=finding_id,
        project_level=project_level,
    )


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(data: NoteCreate, access: ProjectEditor, db: DbSession) -> NoteOut:
    return service.create_note(db, access, data)


@router.patch("/{note_id}", response_model=NoteOut)
def update_note(
    note_id: uuid.UUID, data: NoteUpdate, access: ProjectEditor, db: DbSession
) -> NoteOut:
    return service.update_note(db, access, note_id, data)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: uuid.UUID, access: ProjectEditor, db: DbSession) -> None:
    service.delete_note(db, access, note_id)
