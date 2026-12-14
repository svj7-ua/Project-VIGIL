from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.core.deps import AppSettings, DbSession
from app.core.uploads import FileTooLargeError, file_type_for_mime
from app.modules.evidence import service
from app.modules.evidence.schemas import (
    EvidenceOut,
    EvidenceUpdate,
    TextEvidenceCreate,
    Title,
)
from app.modules.projects.deps import ProjectEditor, ProjectReader

router = APIRouter(prefix="/projects/{project_id}", tags=["evidence"])

# Multipart framing adds a little to the file size.
_OVERHEAD = 64 * 1024


def _reject_oversized(request: Request, settings: AppSettings) -> None:
    """Refuse early when the declared size is already over the limit (before spooling)."""
    declared = request.headers.get("content-length")
    if (
        declared
        and declared.isdigit()
        and int(declared) > settings.max_upload_mb * 1024 * 1024 + _OVERHEAD
    ):
        raise FileTooLargeError


# --- findings -------------------------------------------------------------------------------


@router.get("/findings/{finding_id}/evidence", response_model=list[EvidenceOut])
def list_finding_evidence(
    finding_id: uuid.UUID, access: ProjectReader, db: DbSession
) -> list[EvidenceOut]:
    return service.list_for_parent(db, access, ("finding", finding_id))


@router.post(
    "/findings/{finding_id}/evidence",
    response_model=EvidenceOut,
    status_code=status.HTTP_201_CREATED,
)
def add_finding_text(
    finding_id: uuid.UUID, data: TextEvidenceCreate, access: ProjectEditor, db: DbSession
) -> EvidenceOut:
    return service.create_text(db, access, ("finding", finding_id), data)


@router.post(
    "/findings/{finding_id}/evidence/file",
    response_model=EvidenceOut,
    status_code=status.HTTP_201_CREATED,
)
def add_finding_file(
    finding_id: uuid.UUID,
    request: Request,
    access: ProjectEditor,
    db: DbSession,
    settings: AppSettings,
    title: Annotated[Title, Form()],
    file: Annotated[UploadFile, File()],
) -> EvidenceOut:
    _reject_oversized(request, settings)
    return service.create_file(
        db,
        access,
        settings,
        ("finding", finding_id),
        title=title,
        source=file.file,
        filename=file.filename,
    )


# --- vulnerabilities ------------------------------------------------------------------------


@router.get("/vulnerabilities/{vuln_id}/evidence", response_model=list[EvidenceOut])
def list_vulnerability_evidence(
    vuln_id: uuid.UUID, access: ProjectReader, db: DbSession
) -> list[EvidenceOut]:
    return service.list_for_parent(db, access, ("vulnerability", vuln_id))


@router.post(
    "/vulnerabilities/{vuln_id}/evidence",
    response_model=EvidenceOut,
    status_code=status.HTTP_201_CREATED,
)
def add_vulnerability_text(
    vuln_id: uuid.UUID, data: TextEvidenceCreate, access: ProjectEditor, db: DbSession
) -> EvidenceOut:
    return service.create_text(db, access, ("vulnerability", vuln_id), data)


@router.post(
    "/vulnerabilities/{vuln_id}/evidence/file",
    response_model=EvidenceOut,
    status_code=status.HTTP_201_CREATED,
)
def add_vulnerability_file(
    vuln_id: uuid.UUID,
    request: Request,
    access: ProjectEditor,
    db: DbSession,
    settings: AppSettings,
    title: Annotated[Title, Form()],
    file: Annotated[UploadFile, File()],
) -> EvidenceOut:
    _reject_oversized(request, settings)
    return service.create_file(
        db,
        access,
        settings,
        ("vulnerability", vuln_id),
        title=title,
        source=file.file,
        filename=file.filename,
    )


# --- evidence items -------------------------------------------------------------------------


@router.patch("/evidence/{evidence_id}", response_model=EvidenceOut)
def update_evidence(
    evidence_id: uuid.UUID, data: EvidenceUpdate, access: ProjectEditor, db: DbSession
) -> EvidenceOut:
    return service.update(db, access, evidence_id, data)


@router.delete("/evidence/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(
    evidence_id: uuid.UUID, access: ProjectEditor, db: DbSession, settings: AppSettings
) -> None:
    service.delete(db, access, evidence_id, settings)


@router.get("/evidence/{evidence_id}/file")
def download_file(
    evidence_id: uuid.UUID,
    access: ProjectReader,
    db: DbSession,
    settings: AppSettings,
    inline: bool = False,
) -> FileResponse:
    """Always a download, except verified raster images when ``inline`` is requested.

    The content type comes from our own sniffing at upload time, never from the client, and the
    response carries a CSP that forbids everything, so even a mislabelled file cannot run.
    """
    attachment, path = service.attachment_for_download(db, access, settings, evidence_id)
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
