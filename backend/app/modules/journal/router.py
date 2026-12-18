from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.core.deps import AppSettings, DbSession
from app.core.uploads import file_type_for_mime
from app.modules.journal import service
from app.modules.journal.schemas import CategoriesOut, JournalCreate, JournalOut, JournalUpdate
from app.modules.projects.deps import ProjectEditor, ProjectReader
from app.shared.pagination import Page, PageParams, page_params

router = APIRouter(prefix="/projects/{project_id}/journal", tags=["journal"])


@router.get("", response_model=Page[JournalOut])
def list_entries(
    access: ProjectReader,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    host_id: uuid.UUID | None = None,
    port_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    vulnerability_id: uuid.UUID | None = None,
    finding_id: uuid.UUID | None = None,
    credential_id: uuid.UUID | None = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    tool: Annotated[str | None, Query(max_length=128)] = None,
    tag: Annotated[str | None, Query(max_length=40)] = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    order: Literal["asc", "desc"] = "desc",
) -> Page[JournalOut]:
    return service.list_entries(
        db,
        access,
        page,
        q=q,
        host_id=host_id,
        port_id=port_id,
        service_id=service_id,
        vulnerability_id=vulnerability_id,
        finding_id=finding_id,
        credential_id=credential_id,
        category=category,
        tool=tool,
        tag=tag,
        date_from=date_from,
        date_to=date_to,
        order=order,
    )


@router.get("/categories", response_model=CategoriesOut)
def list_categories(access: ProjectReader, db: DbSession) -> CategoriesOut:
    return service.categories(db, access)


@router.post("", response_model=JournalOut, status_code=status.HTTP_201_CREATED)
def create_entry(data: JournalCreate, access: ProjectEditor, db: DbSession) -> JournalOut:
    return service.create_entry(db, access, data)


@router.get("/{entry_id}", response_model=JournalOut)
def get_entry(entry_id: uuid.UUID, access: ProjectReader, db: DbSession) -> JournalOut:
    return service.get_entry(db, access, entry_id)


@router.patch("/{entry_id}", response_model=JournalOut)
def update_entry(
    entry_id: uuid.UUID, data: JournalUpdate, access: ProjectEditor, db: DbSession
) -> JournalOut:
    return service.update_entry(db, access, entry_id, data)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(
    entry_id: uuid.UUID, access: ProjectEditor, db: DbSession, settings: AppSettings
) -> None:
    service.delete_entry(db, access, settings, entry_id)


@router.post(
    "/{entry_id}/attachments", response_model=JournalOut, status_code=status.HTTP_201_CREATED
)
def add_attachment(
    entry_id: uuid.UUID,
    access: ProjectEditor,
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
) -> JournalOut:
    return service.add_attachment(
        db, access, settings, entry_id, source=file.file, filename=file.filename
    )


@router.delete("/{entry_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    entry_id: uuid.UUID,
    attachment_id: uuid.UUID,
    access: ProjectEditor,
    db: DbSession,
    settings: AppSettings,
) -> None:
    service.delete_attachment(db, access, settings, entry_id, attachment_id)


@router.get("/{entry_id}/attachments/{attachment_id}/file")
def download_attachment(
    entry_id: uuid.UUID,
    attachment_id: uuid.UUID,
    access: ProjectReader,
    db: DbSession,
    settings: AppSettings,
    inline: bool = False,
) -> FileResponse:
    """Same rules as evidence files: a download unless a verified raster image is asked inline."""
    attachment, path = service.attachment_for_download(
        db, access, settings, entry_id, attachment_id
    )
    ft = file_type_for_mime(attachment.mime_type)
    disposition = "inline" if (inline and ft is not None and ft.inline) else "attachment"
    return FileResponse(
        path,
        media_type=attachment.mime_type,
        filename=attachment.original_filename,
        content_disposition_type=disposition,
        headers={
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "private, no-store",
        },
    )
