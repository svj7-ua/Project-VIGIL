"""Shared builders for the Phase 3 tests."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.modules.projects.models import ProjectMember
from app.shared.enums import ProjectRole
from tests.conftest import Api, login, make_user


def make_project(authed: Api, name: str = "P") -> str:
    r = authed.post("/api/projects", json={"name": name, "start_date": "2026-01-01"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def make_host(authed: Api, pid: str, name: str = "web-01", ip: str | None = "10.0.0.1") -> str:
    r = authed.post(f"/api/projects/{pid}/hosts", json={"name": name, "ip_address": ip})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def make_port(authed: Api, pid: str, hid: str, number: int = 443) -> str:
    r = authed.post(f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": number})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def setup_project(authed: Api) -> tuple[str, str, str]:
    """(project id, host id, port id)."""
    pid = make_project(authed)
    hid = make_host(authed, pid)
    return pid, hid, make_port(authed, pid, hid)


def add_member(db: Session, pid: str, username: str, role: ProjectRole) -> None:
    user = make_user(db, username)
    db.add(ProjectMember(project_id=uuid.UUID(pid), user_id=user.id, role=role))
    db.commit()


def login_as(second_client: Api, db: Session, pid: str | None, username: str, role: ProjectRole):
    """Log a second browser in as a new user, optionally a member of ``pid`` with ``role``."""
    if pid is None:
        make_user(db, username)
    else:
        add_member(db, pid, username, role)
    login(second_client, username)
    return second_client
