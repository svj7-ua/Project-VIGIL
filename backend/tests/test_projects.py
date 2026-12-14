from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.modules.activity.models import ActivityEvent
from app.modules.audit.models import AuditLogEntry
from app.modules.projects.models import ProjectMember
from app.shared.enums import ProjectRole
from tests.conftest import Api, login, make_user

NEW = {"name": "Pentest ACME", "start_date": "2026-01-10", "client": "ACME"}


def _create(api: Api, **over) -> dict:
    r = api.post("/api/projects", json={**NEW, **over})
    assert r.status_code == 201, r.text
    return r.json()


def test_projects_require_auth(api: Api) -> None:
    assert api.get("/api/projects").status_code == 401
    assert api.client.post("/api/projects", json=NEW).status_code == 401


def test_create_list_get_update(authed: Api, db: Session) -> None:
    p = _create(authed)
    assert p["role"] == "owner" and p["status"] == "planning" and p["name"] == "Pentest ACME"

    assert [x["id"] for x in authed.get("/api/projects").json()] == [p["id"]]
    assert authed.get(f"/api/projects/{p['id']}").json()["client"] == "ACME"

    r = authed.patch(f"/api/projects/{p['id']}", json={"status": "active", "name": " Renamed "})
    assert r.status_code == 200
    assert r.json()["status"] == "active" and r.json()["name"] == "Renamed"

    actions = [e.action for e in db.query(ActivityEvent).order_by(ActivityEvent.occurred_at)]
    assert actions == ["created", "updated"]


def test_archive_is_recorded(authed: Api, db: Session) -> None:
    p = _create(authed)
    authed.patch(f"/api/projects/{p['id']}", json={"status": "archived"})
    assert "archived" in [e.action for e in db.query(ActivityEvent)]
    assert authed.get("/api/projects", params={"status": "archived"}).json()[0]["id"] == p["id"]
    assert authed.get("/api/projects", params={"status": "active"}).json() == []


def test_end_date_before_start_rejected_on_create_and_update(authed: Api) -> None:
    assert authed.post("/api/projects", json={**NEW, "end_date": "2026-01-01"}).status_code == 422
    p = _create(authed)
    r = authed.patch(f"/api/projects/{p['id']}", json={"end_date": "2025-12-31"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "project.end_before_start"
    assert (
        authed.patch(f"/api/projects/{p['id']}", json={"end_date": "2026-02-01"}).status_code == 200
    )


def test_name_required_and_explicit_null_ignored(authed: Api) -> None:
    assert authed.post("/api/projects", json={**NEW, "name": "  "}).status_code == 422
    p = _create(authed)
    r = authed.patch(f"/api/projects/{p['id']}", json={"name": None, "client": None})
    assert (
        r.status_code == 200 and r.json()["name"] == "Pentest ACME" and r.json()["client"] is None
    )


def test_search_treats_wildcards_literally(authed: Api) -> None:
    _create(authed, name="100% coverage")
    _create(authed, name="other")
    assert len(authed.get("/api/projects", params={"q": "%"}).json()) == 1
    assert len(authed.get("/api/projects", params={"q": "COVER"}).json()) == 1


def test_delete_cascades_and_is_audited(authed: Api, db: Session) -> None:
    p = _create(authed)
    authed.post(f"/api/projects/{p['id']}/targets", json={"type": "ipv4", "value": "10.0.0.1"})
    assert authed.delete(f"/api/projects/{p['id']}").status_code == 204
    assert authed.get(f"/api/projects/{p['id']}").status_code == 404
    assert db.query(ActivityEvent).count() == 0  # timeline goes with the project
    entry = db.query(AuditLogEntry).filter_by(event="project.deleted").one()
    assert entry.details["name"] == "Pentest ACME"  # the audit log survives


def test_state_changing_request_without_csrf_rejected(authed: Api) -> None:
    assert authed.client.post("/api/projects", json=NEW).status_code == 403


# --- authorisation between users -----------------------------------------------------------


def test_other_users_cannot_see_or_touch_a_project(
    authed: Api, second_client: Api, db: Session
) -> None:
    p = _create(authed)
    make_user(db, "mallory")
    login(second_client, "mallory")

    assert second_client.get("/api/projects").json() == []
    for r in (
        second_client.get(f"/api/projects/{p['id']}"),
        second_client.patch(f"/api/projects/{p['id']}", json={"name": "x"}),
        second_client.delete(f"/api/projects/{p['id']}"),
        second_client.get(f"/api/projects/{p['id']}/targets"),
        second_client.post(
            f"/api/projects/{p['id']}/targets", json={"type": "ipv4", "value": "1.1.1.1"}
        ),
    ):
        assert r.status_code == 404  # not 403: ids cannot be probed
        assert r.json()["error"]["code"] == "project.not_found"
    assert authed.get(f"/api/projects/{p['id']}").json()["name"] == "Pentest ACME"


def test_roles_viewer_reads_editor_writes_only_owner_deletes(
    authed: Api, second_client: Api, db: Session
) -> None:
    p = _create(authed)
    bob = make_user(db, "bob")
    member = ProjectMember(project_id=uuid.UUID(p["id"]), user_id=bob.id, role=ProjectRole.VIEWER)
    db.add(member)
    db.commit()
    login(second_client, "bob")

    url = f"/api/projects/{p['id']}"
    assert second_client.get(url).status_code == 200
    assert second_client.get(url).json()["role"] == "viewer"
    r = second_client.post(f"{url}/targets", json={"type": "ipv4", "value": "1.1.1.1"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "project.insufficient_role"

    member.role = ProjectRole.EDITOR
    db.commit()
    assert (
        second_client.post(f"{url}/targets", json={"type": "ipv4", "value": "1.1.1.1"}).status_code
        == 201
    )
    assert second_client.delete(url).status_code == 403  # owner only
    assert authed.delete(url).status_code == 204
