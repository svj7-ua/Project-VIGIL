"""System endpoints (health and version)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__
from app.core.database import get_db

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    database: Literal["ok"]


@router.get("/health", response_model=HealthResponse)
def health(db: Annotated[Session, Depends(get_db, scope="function")]) -> HealthResponse:
    db.execute(text("SELECT 1"))
    return HealthResponse(status="ok", version=__version__, database="ok")
