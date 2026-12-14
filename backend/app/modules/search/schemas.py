from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel

HitKind = Literal["target", "host", "service", "vulnerability", "finding", "note"]
LinkKind = Literal["target", "host", "vulnerability", "finding", "project"]


class SearchHit(BaseModel):
    kind: HitKind
    id: uuid.UUID
    title: str
    detail: str | None = None
    severity: str | None = None
    # Where the UI sends the user: the page of this entity, or of the one a note/service hangs from.
    link_kind: LinkKind
    link_id: uuid.UUID | None = None


class SearchGroup(BaseModel):
    kind: HitKind
    total: int
    items: list[SearchHit]


class SearchOut(BaseModel):
    q: str
    groups: list[SearchGroup]  # only kinds with at least one match
