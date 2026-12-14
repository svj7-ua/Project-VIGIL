from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import DbSession
from app.modules.projects.deps import ProjectReader
from app.modules.search import service
from app.modules.search.schemas import SearchOut

router = APIRouter(prefix="/projects/{project_id}/search", tags=["search"])


@router.get("", response_model=SearchOut)
def search(
    access: ProjectReader,
    db: DbSession,
    q: Annotated[str, Query(min_length=2, max_length=100)],
    limit: Annotated[int, Query(ge=1, le=25)] = 8,
) -> SearchOut:
    query = q.strip()
    if len(query) < 2:
        return SearchOut(q=query, groups=[])
    return service.search_project(db, access.project.id, query, limit)
