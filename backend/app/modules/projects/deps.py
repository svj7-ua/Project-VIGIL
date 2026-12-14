"""Authorisation dependencies for every route under ``/projects/{project_id}/...``.

Use ``ProjectReader`` for GET, ``ProjectEditor`` for create/update/delete of project data
and ``ProjectOwner`` for owner-only actions (deleting the project).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends

from app.core.deps import CurrentAuth, DbSession
from app.modules.projects.service import ProjectContext, get_access
from app.shared.enums import ProjectRole


def _access(min_role: ProjectRole):
    def dependency(project_id: uuid.UUID, ctx: CurrentAuth, db: DbSession) -> ProjectContext:
        return get_access(db, ctx.user, project_id, min_role)

    return dependency


ProjectReader = Annotated[ProjectContext, Depends(_access(ProjectRole.VIEWER))]
ProjectEditor = Annotated[ProjectContext, Depends(_access(ProjectRole.EDITOR))]
ProjectOwner = Annotated[ProjectContext, Depends(_access(ProjectRole.OWNER))]
