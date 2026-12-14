from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.core.deps import AppSettings, DbSession
from app.core.errors import ValidationFailedError
from app.core.uploads import FileTooLargeError
from app.modules.imports import service
from app.modules.imports.schemas import ApplyOut, PreviewOut
from app.modules.projects.deps import ProjectEditor

router = APIRouter(prefix="/projects/{project_id}/imports", tags=["imports"])


# Plain ``def`` routes (like evidence uploads): parsing and the database work are blocking, so
# FastAPI runs them in its thread pool instead of freezing the event loop.
def _read(file: UploadFile, max_mb: int) -> bytes:
    """Read the upload into memory, never more than the configured limit."""
    data = file.file.read(max_mb * 1024 * 1024 + 1)
    if len(data) > max_mb * 1024 * 1024:
        raise FileTooLargeError(max_mb=max_mb)
    if not data:
        raise ValidationFailedError("import.invalid_xml")
    return data


@router.post("/nmap/preview", response_model=PreviewOut)
def preview_nmap(
    access: ProjectEditor,
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
) -> PreviewOut:
    """Read an Nmap XML and report what importing it would do. Writes nothing."""
    return service.preview(db, access, _read(file, settings.max_upload_mb))


@router.post("/nmap/apply", response_model=ApplyOut)
def apply_nmap(
    access: ProjectEditor,
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
    addresses: Annotated[list[str], Form()],
    create_hosts: Annotated[bool, Form()] = True,
) -> ApplyOut:
    """Import the chosen addresses of an Nmap XML, all or nothing."""
    data = _read(file, settings.max_upload_mb)
    return service.apply(db, access, data, addresses, create_hosts=create_hosts)
