from __future__ import annotations

from sqlalchemy.orm import Session

from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import add_member, login_as, make_host, make_port, make_project, setup_project
from tests.test_findings import finding
from tests.test_vulnerabilities import vuln


def note(authed: Api, pid: str, body: str = "Remember to retest", **target) -> dict:
    r = authed.post(f"/api/projects/{pid}/notes", json={"body": body, **target})
    assert r.status_code == 201, r.text
    return r.json()


def test_notes_on_every_kind_of_target_and_filters(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    v = vuln(authed, pid, hid)
    f = finding(authed, pid)
    note(authed, pid, "project level")
    note(authed, pid, "on host", host_id=hid)
    note(authed, pid, "on port", port_id=port)
    note(authed, pid, "on vuln", vulnerability_id=v["id"])
    n = note(authed, pid, "on finding — **bold** <script>alert(1)</script>", finding_id=f["id"])
    assert "<script>" in n["body"]  # stored verbatim; the UI renders Markdown without HTML
    assert n["author_name"] == "admin" and n["can_edit"] is True

    url = f"/api/projects/{pid}/notes"
    assert authed.get(url).json()["total"] == 5
    assert authed.get(f"{url}?project_level=true").json()["items"][0]["body"] == "project level"
    assert authed.get(f"{url}?host_id={hid}").json()["total"] == 1
    assert authed.get(f"{url}?port_id={port}").json()["total"] == 1
    assert authed.get(f"{url}?vulnerability_id={v['id']}").json()["total"] == 1
    assert authed.get(f"{url}?finding_id={f['id']}").json()["total"] == 1
    assert authed.get(f"{url}?q=PROJECT").json()["total"] == 1


def test_target_rules(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    other = make_project(authed, "Other")
    other_host = make_host(authed, other)
    other_port = make_port(authed, other, other_host)
    other_vuln = vuln(authed, other, other_host)
    other_finding = finding(authed, other)
    url = f"/api/projects/{pid}/notes"

    assert authed.post(url, json={"body": "x", "host_id": hid, "port_id": port}).status_code == 422
    assert authed.post(url, json={"body": "   "}).status_code == 422
    for target, code in [
        ({"host_id": other_host}, "host.not_found"),
        ({"port_id": other_port}, "port.not_found"),
        ({"vulnerability_id": other_vuln["id"]}, "vulnerability.not_found"),
        ({"finding_id": other_finding["id"]}, "finding.not_found"),
    ]:
        r = authed.post(url, json={"body": "x", **target})
        assert r.status_code == 404 and r.json()["error"]["code"] == code, target


def test_only_the_author_or_an_owner_may_edit_or_delete(
    authed: Api, second_client: Api, db: Session
) -> None:
    pid, hid, _ = setup_project(authed)
    mine = note(authed, pid, "owner's note")
    login_as(second_client, db, pid, "eve", ProjectRole.EDITOR)
    theirs = second_client.post(f"/api/projects/{pid}/notes", json={"body": "eve's note"}).json()
    url = f"/api/projects/{pid}/notes"

    # An editor cannot touch someone else's note, but can edit their own.
    r = second_client.patch(f"{url}/{mine['id']}", json={"body": "hijack"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "note.not_author"
    assert second_client.delete(f"{url}/{mine['id']}").status_code == 403
    assert (
        second_client.patch(f"{url}/{theirs['id']}", json={"body": "mine now"}).status_code == 200
    )
    listed = {n["body"]: n["can_edit"] for n in second_client.get(url).json()["items"]}
    assert listed["mine now"] is True and listed["owner's note"] is False

    # The project owner can moderate anyone's note.
    assert authed.patch(f"{url}/{theirs['id']}", json={"body": "moderated"}).status_code == 200
    assert authed.delete(f"{url}/{theirs['id']}").status_code == 204


def test_viewers_read_but_cannot_write_and_outsiders_see_nothing(
    authed: Api, second_client: Api, db: Session
) -> None:
    pid, hid, _ = setup_project(authed)
    n = note(authed, pid)
    url = f"/api/projects/{pid}/notes"
    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)
    assert second_client.get(url).status_code == 404
    assert second_client.patch(f"{url}/{n['id']}", json={"body": "x"}).status_code == 404
    mine = make_project(second_client, "Mine")
    assert (
        second_client.patch(f"/api/projects/{mine}/notes/{n['id']}", json={"body": "x"}).status_code
        == 404
    )

    add_member(db, pid, "vera", ProjectRole.VIEWER)
    from tests.conftest import login

    login(second_client, "vera")
    got = second_client.get(url).json()["items"][0]
    assert got["can_edit"] is False
    assert second_client.post(url, json={"body": "x"}).status_code == 403


def test_deleting_the_target_deletes_its_notes(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    note(authed, pid, "on host", host_id=hid)
    note(authed, pid, "project")
    authed.delete(f"/api/projects/{pid}/hosts/{hid}")
    assert [n["body"] for n in authed.get(f"/api/projects/{pid}/notes").json()["items"]] == [
        "project"
    ]


def test_activity_timeline(authed: Api, second_client: Api, db: Session) -> None:
    pid, hid, _ = setup_project(authed)
    v = vuln(authed, pid, hid, title="XSS")
    authed.patch(f"/api/projects/{pid}/vulnerabilities/{v['id']}", json={"status": "confirmed"})
    f = finding(authed, pid, title="Report me")
    note(authed, pid, "a note")
    authed.post(
        f"/api/projects/{pid}/findings/{f['id']}/evidence", json={"title": "t", "content": "c"}
    )
    authed.delete(f"/api/projects/{pid}/vulnerabilities/{v['id']}")

    url = f"/api/projects/{pid}/activity"
    page = authed.get(url).json()
    kinds = {(e["entity_type"], e["action"]) for e in page["items"]}
    assert {
        ("host", "created"),
        ("port", "created"),
        ("vulnerability", "created"),
        ("vulnerability", "updated"),
        ("vulnerability", "deleted"),
        ("finding", "created"),
        ("note", "created"),
        ("evidence", "created"),
    } <= kinds
    assert page["items"][0]["occurred_at"] >= page["items"][-1]["occurred_at"]  # newest first
    assert page["items"][0]["user_name"] == "admin"

    upd = authed.get(f"{url}?entity_type=vulnerability&action=updated").json()["items"]
    assert len(upd) == 1 and upd[0]["changes"]["status"] == ["open", "confirmed"]
    # The deleted entity is still described by the timeline.
    deleted = authed.get(f"{url}?action=deleted").json()["items"][0]
    assert deleted["summary"] == "XSS"
    assert authed.get(f"{url}?entity_id={v['id']}").json()["total"] == 3
    assert authed.get(f"{url}?limit=2").json()["items"].__len__() == 2

    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)
    assert second_client.get(url).status_code == 404
