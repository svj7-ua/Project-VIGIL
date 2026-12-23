"""PDF report of a project. Read-only; every download is written to the audit log."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.core.database import utcnow
from app.core.deps import DbSession, client_info
from app.modules.audit import service as audit
from app.modules.export.service import filename
from app.modules.projects.deps import ProjectReader
from app.modules.report.builder import build_report
from app.modules.report.texts import LANGUAGES
from app.modules.report.walkthrough import WalkthroughOut, build_walkthrough

router = APIRouter(prefix="/projects/{project_id}", tags=["report"])


@router.get("/report.pdf")
def project_report(
    access: ProjectReader,
    db: DbSession,
    request: Request,
    lang: Annotated[str, Query(max_length=8)] = "es-ES",
) -> Response:
    language = lang if lang in LANGUAGES else "es-ES"
    body = build_report(db, access.project, language)
    ip, ua = client_info(request)
    audit.log(
        db,
        "project.exported",
        user_id=access.user.id,
        ip_address=ip,
        user_agent=ua,
        project_id=str(access.project.id),
        export="report.pdf",
    )
    name = filename(access.project, "report.pdf")
    return Response(
        content=body,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "no-store",
        },
    )


@router.get("/walkthrough", response_model=WalkthroughOut)
def walkthrough(access: ProjectReader, db: DbSession) -> WalkthroughOut:
    """Data of the walkthrough report; the browser lays it out and prints it to PDF."""
    return build_walkthrough(db, access, utcnow())
