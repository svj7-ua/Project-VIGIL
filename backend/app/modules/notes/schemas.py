from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50_000)]


class NoteCreate(BaseModel):
    """At most one target; none means a project-level note."""

    body: Body
    host_id: uuid.UUID | None = None
    port_id: uuid.UUID | None = None
    vulnerability_id: uuid.UUID | None = None
    finding_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _single_target(self) -> NoteCreate:
        targets = [self.host_id, self.port_id, self.vulnerability_id, self.finding_id]
        if sum(t is not None for t in targets) > 1:
            raise ValueError("note.single_target")
        return self


class NoteUpdate(BaseModel):
    body: Body


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    author_id: uuid.UUID | None
    author_name: str | None = None
    body: str
    host_id: uuid.UUID | None
    port_id: uuid.UUID | None
    vulnerability_id: uuid.UUID | None
    finding_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    #: Whether the requesting user may edit/delete it (author or project owner).
    can_edit: bool = False
