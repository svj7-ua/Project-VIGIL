"""Archived projects are read-only; un-archiving puts them back where they were."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_project


def _status(authed: Api, pid: str, status: str) -> dict:
    r = authed.patch(f"/api/projects/{pid}", json={"status": status})
    assert r.status_code == 200, r.text
    return r.json()


def test_archived_project_refuses_every_write_but_stays_readable(authed: Api) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid, "web", "10.0.0.1")
    _status(authed, pid, "archived")

    assert authed.get(f"/api/projects/{pid}/hosts").status_code == 200
    assert authed.get(f"/api/projects/{pid}/hosts/{hid}").status_code == 200
    for r in (
        authed.post(f"/api/projects/{pid}/hosts", json={"name": "x", "ip_address": "10.0.0.2"}),
        authed.patch(f"/api/projects/{pid}/hosts/{hid}", json={"name": "y"}),
        authed.delete(f"/api/projects/{pid}/hosts/{hid}"),
        authed.post(f"/api/projects/{pid}/notes", json={"title": "n", "content": "c"}),
        authed.patch(f"/api/projects/{pid}", json={"name": "renamed"}),
    ):
        assert r.status_code == 403, r.text
        assert r.json()["error"]["code"] == "project.archived"
    assert authed.get(f"/api/projects/{pid}/hosts").json()["total"] == 1


def test_unarchive_restores_the_previous_status(authed: Api) -> None:
    pid = make_project(authed)
    _status(authed, pid, "completed")
    archived = _status(authed, pid, "archived")
    assert archived["status_before_archive"] == "completed"

    r = authed.post(f"/api/projects/{pid}/unarchive")
    assert r.status_code == 200
    assert r.json()["status"] == "completed" and r.json()["status_before_archive"] is None
    # Writable again.
    assert (
        authed.post(
            f"/api/projects/{pid}/hosts", json={"name": "x", "ip_address": "10.0.0.2"}
        ).status_code
        == 201
    )
    acts = authed.get(f"/api/projects/{pid}/activity").json()["items"]
    assert [a["action"] for a in acts if a["entity_type"] == "project"][:2] == [
        "unarchived",
        "archived",
    ]


def test_unarchive_only_works_on_archived_projects(authed: Api) -> None:
    pid = make_project(authed)
    r = authed.post(f"/api/projects/{pid}/unarchive")
    assert r.status_code == 409 and r.json()["error"]["code"] == "project.not_archived"


def test_leaving_the_archive_through_the_form_forgets_the_saved_status(authed: Api) -> None:
    pid = make_project(authed)
    _status(authed, pid, "planning")
    _status(authed, pid, "archived")
    out = _status(authed, pid, "active")
    assert out["status"] == "active" and out["status_before_archive"] is None


def test_a_viewer_cannot_unarchive(authed: Api, second_client, db: Session) -> None:
    pid = make_project(authed)
    _status(authed, pid, "archived")
    login_as(second_client, db, pid, "viewer1", ProjectRole.VIEWER)
    assert second_client.post(f"/api/projects/{pid}/unarchive").status_code == 403
    assert second_client.get(f"/api/projects/{pid}").status_code == 200


def test_the_owner_can_still_delete_an_archived_project(authed: Api) -> None:
    pid = make_project(authed)
    _status(authed, pid, "archived")
    assert authed.delete(f"/api/projects/{pid}").status_code == 204
