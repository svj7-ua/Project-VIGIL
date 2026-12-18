from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.modules.journal.schemas import Category, Tool, normalize_tags

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Syntax = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
Text = Annotated[str, StringConstraints(max_length=20_000)]


class CommandParam(BaseModel):
    """A placeholder used in the syntax, e.g. ``<TARGET>``."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    description: Annotated[str, StringConstraints(max_length=300)] = ""
    default: Annotated[str, StringConstraints(max_length=200)] = ""


class _Fields(BaseModel):
    @field_validator("tags", check_fields=False)
    @classmethod
    def _tags(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else normalize_tags(v)

    @field_validator("parameters", check_fields=False)
    @classmethod
    def _params(cls, v: list[CommandParam] | None) -> list[CommandParam] | None:
        if v is not None and len(v) > 30:
            raise ValueError("command.too_many_parameters")
        return v


class CommandCreate(_Fields):
    name: Name
    description: Text = ""
    tool: Tool | None = None
    syntax: Syntax
    parameters: list[CommandParam] = []
    expected_output: Text = ""
    category: Category | None = None
    tags: list[str] = []


class CommandUpdate(_Fields):
    name: Name | None = None
    description: Text | None = None
    tool: Tool | None = None
    syntax: Syntax | None = None
    parameters: list[CommandParam] | None = None
    expected_output: Text | None = None
    category: Category | None = None
    tags: list[str] | None = None


class CommandOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: str
    tool: str | None
    syntax: str
    parameters: list[CommandParam]
    expected_output: str
    category: str | None
    tags: list[str]
    created_at: datetime
    updated_at: datetime
