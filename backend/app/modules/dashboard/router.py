from __future__ import annotations

from fastapi import APIRouter

from app.core.deps import DbSession
from app.modules.dashboard import service
from app.modules.dashboard.schemas import DashboardOut
from app.modules.projects.deps import ProjectReader

router = APIRouter(prefix="/projects/{project_id}/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def dashboard(access: ProjectReader, db: DbSession) -> DashboardOut:
    return service.build_dashboard(db, access.project.id)
