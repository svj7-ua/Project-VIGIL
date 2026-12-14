from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.modules.activity.models import ActivityEvent
from app.modules.hosts.models import Host
from tests.conftest import Api, login, make_user


def project(authed: Api, name="P") -> str:
    return authed.post("/api/projects", json={"name": name, "start_date": "2026-01-01"}).json()[
        "id"
    ]


def host(authed: Api, pid: str, **over) -> dict:
    body = {"name": "web-01", "ip_address": "10.0.0.1", **over}
    r = authed.post(f"/api/projects/{pid}/hosts", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_host_crud_and_normalisation(authed: Api) -> None:
    pid = project(authed)
    h = host(
        authed, pid, ip_address=" 2001:0DB8::0001 ", hostname="WEB-01.Example.COM.", os_name="Linux"
    )
    assert h["ip_address"] == "2001:db8::1" and h["hostname"] == "web-01.example.com"
    assert h["status"] == "unknown" and h["ports_total"] == 0 and h["tags"] == []

    r = authed.patch(f"/api/projects/{pid}/hosts/{h['id']}", json={"status": "up", "os_name": ""})
    assert r.json()["status"] == "up" and r.json()["os_name"] is None
    assert authed.get(f"/api/projects/{pid}/hosts/{h['id']}").json()["name"] == "web-01"
    assert authed.delete(f"/api/projects/{pid}/hosts/{h['id']}").status_code == 204
    assert authed.get(f"/api/projects/{pid}/hosts/{h['id']}").status_code == 404


def test_host_needs_an_address_or_hostname(authed: Api) -> None:
    pid = project(authed)
    r = authed.post(f"/api/projects/{pid}/hosts", json={"name": "x"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "host.address_required"
    r = authed.post(f"/api/projects/{pid}/hosts", json={"name": "x", "ip_address": "300.1.1.1"})
    assert r.json()["error"]["code"] == "validation.ip_invalid"
    h = host(authed, pid)
    r = authed.patch(f"/api/projects/{pid}/hosts/{h['id']}", json={"ip_address": None})
    assert r.json()["error"]["code"] == "host.address_required"


def test_duplicate_host_conflict_but_vhosts_allowed(authed: Api) -> None:
    pid = project(authed)
    host(authed, pid)
    r = authed.post(f"/api/projects/{pid}/hosts", json={"name": "dup", "ip_address": "10.0.0.1"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "host.duplicate"
    # same IP, different hostname = virtual host: allowed
    host(authed, pid, name="vhost", hostname="app.example.com")


def test_tags_are_created_deduplicated_and_replaced(authed: Api) -> None:
    pid = project(authed)
    h = host(authed, pid, tags=["Web", "web ", "  DMZ  ", "Prod"])
    assert h["tags"] == ["DMZ", "Prod", "Web"]
    assert [t["name"] for t in authed.get(f"/api/projects/{pid}/tags").json()] == [
        "DMZ",
        "Prod",
        "Web",
    ]

    h2 = host(authed, pid, name="db", ip_address="10.0.0.2", tags=["WEB"])
    assert h2["tags"] == ["Web"]  # reuses the existing tag, case-insensitively
    assert len(authed.get(f"/api/projects/{pid}/tags").json()) == 3

    r = authed.patch(f"/api/projects/{pid}/hosts/{h['id']}", json={"tags": ["db"]})
    assert r.json()["tags"] == ["db"]
    r = authed.patch(f"/api/projects/{pid}/hosts/{h['id']}", json={})
    assert r.json()["tags"] == ["db"]  # omitted = unchanged
    assert authed.get(f"/api/projects/{pid}/hosts", params={"tag": "WEB"}).json()["total"] == 1
    assert (
        authed.post(
            f"/api/projects/{pid}/hosts",
            json={"name": "t", "ip_address": "1.1.1.1", "tags": ["a"] * 21},
        ).status_code
        == 422
    )


def test_parent_hierarchy_and_cycles(authed: Api) -> None:
    pid = project(authed)
    a = host(authed, pid, name="hypervisor", ip_address="10.0.0.1")
    b = host(authed, pid, name="vm", ip_address="10.0.0.2", parent_host_id=a["id"])
    c = host(authed, pid, name="container", ip_address="10.0.0.3", parent_host_id=b["id"])
    assert b["parent_host_id"] == a["id"]

    def patch(host_id, parent):
        return authed.patch(f"/api/projects/{pid}/hosts/{host_id}", json={"parent_host_id": parent})

    assert patch(a["id"], a["id"]).json()["error"]["code"] == "host.parent_cycle"  # itself
    assert patch(a["id"], c["id"]).json()["error"]["code"] == "host.parent_cycle"  # grandchild
    assert patch(c["id"], None).json()["parent_host_id"] is None
    kids = authed.get(f"/api/projects/{pid}/hosts", params={"parent_host_id": a["id"]}).json()
    assert [h["id"] for h in kids["items"]] == [b["id"]]

    # deleting a parent keeps the child
    assert authed.delete(f"/api/projects/{pid}/hosts/{a['id']}").status_code == 204
    assert authed.get(f"/api/projects/{pid}/hosts/{b['id']}").json()["parent_host_id"] is None


def test_cross_project_references_are_rejected(authed: Api) -> None:
    p1, p2 = project(authed, "one"), project(authed, "two")
    foreign_host = host(authed, p2, name="other", ip_address="10.9.9.9")
    foreign_target = authed.post(
        f"/api/projects/{p2}/targets", json={"type": "ipv4", "value": "10.9.9.9"}
    ).json()

    r = authed.post(
        f"/api/projects/{p1}/hosts",
        json={"name": "x", "ip_address": "10.0.0.1", "parent_host_id": foreign_host["id"]},
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "host.parent_not_in_project"
    r = authed.post(
        f"/api/projects/{p1}/hosts",
        json={"name": "x", "ip_address": "10.0.0.1", "target_id": foreign_target["id"]},
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "host.target_not_in_project"
    r = authed.post(
        f"/api/projects/{p1}/hosts",
        json={"name": "x", "ip_address": "10.0.0.1", "target_id": str(uuid.uuid4())},
    )
    assert r.json()["error"]["code"] == "host.target_not_in_project"
    # a host is invisible through another project's URL
    assert authed.get(f"/api/projects/{p1}/hosts/{foreign_host['id']}").status_code == 404
    assert (
        authed.patch(
            f"/api/projects/{p1}/hosts/{foreign_host['id']}", json={"name": "z"}
        ).status_code
        == 404
    )
    assert authed.delete(f"/api/projects/{p1}/hosts/{foreign_host['id']}").status_code == 404


def test_deleting_a_target_keeps_hosts(authed: Api) -> None:
    pid = project(authed)
    t = authed.post(
        f"/api/projects/{pid}/targets", json={"type": "cidr", "value": "10.0.0.0/24"}
    ).json()
    h = host(authed, pid, target_id=t["id"])
    assert authed.delete(f"/api/projects/{pid}/targets/{t['id']}").status_code == 204
    assert authed.get(f"/api/projects/{pid}/hosts/{h['id']}").json()["target_id"] is None


def test_filters_search_and_pagination(authed: Api) -> None:
    pid = project(authed)
    for i in range(1, 6):
        host(
            authed, pid, name=f"srv-{i}", ip_address=f"10.0.0.{i}", status="up" if i % 2 else "down"
        )
    r = authed.get(f"/api/projects/{pid}/hosts", params={"status": "up"}).json()
    assert r["total"] == 3
    assert authed.get(f"/api/projects/{pid}/hosts", params={"q": "srv-4"}).json()["total"] == 1
    assert authed.get(f"/api/projects/{pid}/hosts", params={"q": "%"}).json()["total"] == 0
    page = authed.get(f"/api/projects/{pid}/hosts", params={"limit": 2, "offset": 4}).json()
    assert page["total"] == 5 and len(page["items"]) == 1


def test_naive_first_seen_rejected(authed: Api) -> None:
    pid = project(authed)
    r = authed.post(
        f"/api/projects/{pid}/hosts",
        json={"name": "x", "ip_address": "1.1.1.1", "first_seen_at": "2026-01-01T10:00:00"},
    )
    assert r.status_code == 422
    ok = authed.post(
        f"/api/projects/{pid}/hosts",
        json={"name": "x", "ip_address": "1.1.1.1", "first_seen_at": "2026-01-01T10:00:00Z"},
    )
    assert ok.status_code == 201 and ok.json()["first_seen_at"].startswith("2026-01-01T10:00:00")


def test_host_changes_are_recorded_in_the_timeline(authed: Api, db: Session) -> None:
    pid = project(authed)
    h = host(authed, pid)
    authed.patch(f"/api/projects/{pid}/hosts/{h['id']}", json={"status": "up", "tags": ["x"]})
    authed.patch(f"/api/projects/{pid}/hosts/{h['id']}", json={"status": "up"})  # no change
    events = (
        db.query(ActivityEvent)
        .filter_by(entity_type="host")
        .order_by(ActivityEvent.occurred_at)
        .all()
    )
    assert [e.action for e in events] == ["created", "updated"]
    assert events[1].changes["status"] == ["unknown", "up"] and events[1].changes["tags"] == [
        [],
        ["x"],
    ]


def test_viewer_cannot_modify_hosts(authed: Api, second_client: Api, db: Session) -> None:
    from app.modules.projects.models import ProjectMember
    from app.shared.enums import ProjectRole

    pid = project(authed)
    h = host(authed, pid)
    bob = make_user(db, "bob")
    db.add(ProjectMember(project_id=uuid.UUID(pid), user_id=bob.id, role=ProjectRole.VIEWER))
    db.commit()
    login(second_client, "bob")
    assert second_client.get(f"/api/projects/{pid}/hosts").json()["total"] == 1
    assert (
        second_client.patch(f"/api/projects/{pid}/hosts/{h['id']}", json={"name": "x"}).status_code
        == 403
    )
    assert second_client.delete(f"/api/projects/{pid}/hosts/{h['id']}").status_code == 403
    assert db.query(Host).count() == 1
