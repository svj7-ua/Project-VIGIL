"""Downloads of a project's data. Read-only GETs; every export is written to the audit log."""

from __future__ import annotations

import json

from fastapi import APIRouter, Request, Response

from app.core.deps import DbSession, client_info
from app.modules.audit import service as audit
from app.modules.export import service
from app.modules.projects.deps import ProjectReader

router = APIRouter(prefix="/projects/{project_id}", tags=["export"])


def _download(body: str, name: str, media_type: str) -> Response:
    return Response(
        content=body.encode("utf-8"),
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


def _audit(db: DbSession, request: Request, access: ProjectReader, what: str) -> None:
    ip, ua = client_info(request)
    audit.log(
        db,
        "project.exported",
        user_id=access.user.id,
        ip_address=ip,
        user_agent=ua,
        project_id=str(access.project.id),
        export=what,
    )


@router.get("/export.json")
def export_json(access: ProjectReader, db: DbSession, request: Request) -> Response:
    data = service.export_json(db, access.project)
    _audit(db, request, access, "json")
    body = json.dumps(data, ensure_ascii=False, indent=2)
    return _download(body, service.filename(access.project, "export.json"), "application/json")


@router.get("/export/{entity}.csv")
def export_csv(entity: str, access: ProjectReader, db: DbSession, request: Request) -> Response:
    body = service.export_csv(db, access.project, entity)  # unknown entity -> 404
    _audit(db, request, access, f"csv:{entity}")
    return _download(
        body, service.filename(access.project, f"{entity}.csv"), "text/csv; charset=utf-8"
    )
