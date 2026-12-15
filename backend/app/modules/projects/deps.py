"""Authorisation dependencies for every route under ``/projects/{project_id}/...``.

Use ``ProjectReader`` for GET, ``ProjectEditor`` for create/update/delete of project data
and ``ProjectOwner`` for owner-only actions (deleting the project).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends

from app.core.deps import CurrentAuth, DbSession
from app.core.errors import ForbiddenError
from app.modules.projects.service import ProjectContext, get_access
from app.shared.enums import ProjectRole, ProjectStatus


def _access(min_role: ProjectRole, *, writes_data: bool = False):
    """``writes_data``: the route changes the project's contents, so an archived project (which is
    read-only) refuses it. Reading, deleting the project and un-archiving do not."""

    def dependency(project_id: uuid.UUID, ctx: CurrentAuth, db: DbSession) -> ProjectContext:
        access = get_access(db, ctx.user, project_id, min_role)
        if writes_data and access.project.status == ProjectStatus.ARCHIVED:
            raise ForbiddenError("project.archived")
        return access

    return dependency


ProjectReader = Annotated[ProjectContext, Depends(_access(ProjectRole.VIEWER))]
ProjectEditor = Annotated[ProjectContext, Depends(_access(ProjectRole.EDITOR, writes_data=True))]
#: Editor access that also works on an archived project (only to change its status).
ProjectStatusEditor = Annotated[ProjectContext, Depends(_access(ProjectRole.EDITOR))]
ProjectOwner = Annotated[ProjectContext, Depends(_access(ProjectRole.OWNER))]
