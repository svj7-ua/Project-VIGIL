from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID | None
    action: str
    summary: str | None
    changes: dict[str, Any]
    occurred_at: datetime
    user_id: uuid.UUID | None
    user_name: str | None = None
