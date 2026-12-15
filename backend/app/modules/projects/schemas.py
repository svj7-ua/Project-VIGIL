from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.shared.enums import ProjectRole, ProjectStatus

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Client = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class ProjectCreate(BaseModel):
    name: Name
    description: str = Field(default="", max_length=10_000)
    client: Client | None = None
    start_date: date
    end_date: date | None = None
    status: ProjectStatus = ProjectStatus.PLANNING
    general_notes: str = Field(default="", max_length=50_000)

    @model_validator(mode="after")
    def _dates(self) -> ProjectCreate:
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("project.end_before_start")
        return self


class ProjectUpdate(BaseModel):
    name: Name | None = None
    description: str | None = Field(default=None, max_length=10_000)
    client: Client | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: ProjectStatus | None = None
    general_notes: str | None = Field(default=None, max_length=50_000)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    client: str | None
    start_date: date
    end_date: date | None
    status: ProjectStatus
    status_before_archive: ProjectStatus | None = None
    general_notes: str
    created_at: datetime
    updated_at: datetime
    role: ProjectRole
