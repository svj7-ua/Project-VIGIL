from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.modules.ports.models import PortObservation, Service
from tests.conftest import Api


def setup_host(authed: Api, name="web-01", ip="10.0.0.1"):
    pid = authed.post("/api/projects", json={"name": "P", "start_date": "2026-01-01"}).json()["id"]
    h = authed.post(f"/api/projects/{pid}/hosts", json={"name": name, "ip_address": ip}).json()
    return pid, h["id"]


def add_port(authed: Api, pid: str, hid: str, **over) -> dict:
    r = authed.post(
        f"/api/projects/{pid}/hosts/{hid}/ports",
        json={"number": 443, "protocol": "tcp", "state": "open", **over},
    )
    assert r.status_code == 201, r.text
    return r.json()


SSH = {
    "name": "ssh",
    "product": "OpenSSH",
    "version": "7.4",
    "banner": "SSH-2.0-OpenSSH_7.4",
    "is_outdated": True,
}


def test_create_port_with_service(authed: Api) -> None:
    pid, hid = setup_host(authed)
    p = add_port(authed, pid, hid, number=22, service=SSH)
    assert p["number"] == 22 and p["state"] == "open"
    assert p["service"]["name"] == "ssh" and p["service"]["is_outdated"] is True
    assert p["service"]["references"] == []
    assert authed.get(f"/api/projects/{pid}/hosts/{hid}/ports").json()[0]["id"] == p["id"]
    assert authed.get(f"/api/projects/{pid}/hosts/{hid}").json()["ports_open"] == 1


def test_port_number_and_protocol_validation(authed: Api) -> None:
    pid, hid = setup_host(authed)
    for bad in (0, 65536, -1):
        assert (
            authed.post(f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": bad}).status_code
            == 422
        )
    assert (
        authed.post(
            f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": 80, "protocol": "sctp"}
        ).status_code
        == 422
    )
    assert (
        authed.post(
            f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": 80, "state": "weird"}
        ).status_code
        == 422
    )


def test_duplicate_port_conflict_but_other_protocol_ok(authed: Api) -> None:
    pid, hid = setup_host(authed)
    add_port(authed, pid, hid, number=53, protocol="udp")
    r = authed.post(
        f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": 53, "protocol": "udp"}
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "port.duplicate"
    add_port(authed, pid, hid, number=53, protocol="tcp")


def test_every_update_appends_an_observation_and_keeps_history(authed: Api, db: Session) -> None:
    pid, hid = setup_host(authed)
    p = add_port(
        authed, pid, hid, number=22, state="open", service={"name": "ssh", "version": "7.4"}
    )
    r = authed.patch(
        f"/api/projects/{pid}/ports/{p['id']}", json={"service": {"name": "ssh", "version": "9.6"}}
    )
    assert r.json()["service"]["version"] == "9.6"
    authed.patch(f"/api/projects/{pid}/ports/{p['id']}", json={"state": "filtered"})
    authed.patch(f"/api/projects/{pid}/ports/{p['id']}", json={})  # seen again, nothing changed

    hist = authed.get(f"/api/projects/{pid}/ports/{p['id']}/observations").json()
    assert hist["total"] == 4
    newest_first = [(o["state"], o["service_version"]) for o in hist["items"]]
    assert newest_first == [
        ("filtered", "9.6"),
        ("filtered", "9.6"),
        ("open", "9.6"),
        ("open", "7.4"),
    ]
    assert all(
        o["number"] == 22 and o["protocol"] == "tcp" and o["source"] == "manual"
        for o in hist["items"]
    )
    # snapshots are never rewritten: the oldest still says 7.4
    assert db.query(PortObservation).filter_by(service_version="7.4").count() == 1


def test_omitted_service_is_kept_and_null_removes_it(authed: Api, db: Session) -> None:
    pid, hid = setup_host(authed)
    p = add_port(authed, pid, hid, service=SSH)
    r = authed.patch(f"/api/projects/{pid}/ports/{p['id']}", json={"state": "closed"})
    assert r.json()["service"]["name"] == "ssh"
    r = authed.patch(f"/api/projects/{pid}/ports/{p['id']}", json={"service": None})
    assert r.json()["service"] is None
    assert db.query(Service).count() == 0
    # the observation reflects the removal
    newest = authed.get(f"/api/projects/{pid}/ports/{p['id']}/observations").json()["items"][0]
    assert newest["service_name"] is None


def test_deleting_a_port_keeps_its_history(authed: Api, db: Session) -> None:
    pid, hid = setup_host(authed)
    p = add_port(authed, pid, hid, number=8080, service={"name": "http"})
    authed.patch(f"/api/projects/{pid}/ports/{p['id']}", json={"state": "closed"})
    assert authed.delete(f"/api/projects/{pid}/ports/{p['id']}").status_code == 204
    assert authed.get(f"/api/projects/{pid}/ports/{p['id']}").status_code == 404
    assert db.query(Service).count() == 0
    kept = db.query(PortObservation).order_by(PortObservation.observed_at).all()
    assert len(kept) == 2 and all(o.port_id is None and o.number == 8080 for o in kept)
    # re-adding the same port starts a fresh live row; old history stays separate
    q = add_port(authed, pid, hid, number=8080)
    assert authed.get(f"/api/projects/{pid}/ports/{q['id']}/observations").json()["total"] == 1


def test_deleting_the_host_removes_ports_and_history(authed: Api, db: Session) -> None:
    pid, hid = setup_host(authed)
    add_port(authed, pid, hid, service=SSH)
    assert authed.delete(f"/api/projects/{pid}/hosts/{hid}").status_code == 204
    assert db.query(PortObservation).count() == 0 and db.query(Service).count() == 0


def test_observing_bumps_last_seen_of_port_and_host(authed: Api) -> None:
    pid, hid = setup_host(authed)
    p = add_port(authed, pid, hid)
    before_host = authed.get(f"/api/projects/{pid}/hosts/{hid}").json()["last_seen_at"]
    after = authed.patch(f"/api/projects/{pid}/ports/{p['id']}", json={"state": "open"}).json()
    assert (
        after["last_seen_at"] > p["last_seen_at"] and after["first_seen_at"] == p["first_seen_at"]
    )
    assert authed.get(f"/api/projects/{pid}/hosts/{hid}").json()["last_seen_at"] > before_host


def test_ports_are_isolated_between_projects(authed: Api) -> None:
    p1, h1 = setup_host(authed)
    port = add_port(authed, p1, h1)
    p2 = authed.post("/api/projects", json={"name": "Q", "start_date": "2026-01-01"}).json()["id"]
    assert authed.get(f"/api/projects/{p2}/ports/{port['id']}").status_code == 404
    assert (
        authed.patch(f"/api/projects/{p2}/ports/{port['id']}", json={"state": "closed"}).status_code
        == 404
    )
    assert authed.delete(f"/api/projects/{p2}/ports/{port['id']}").status_code == 404
    assert authed.get(f"/api/projects/{p2}/ports/{port['id']}/observations").status_code == 404
    assert (
        authed.post(f"/api/projects/{p2}/hosts/{h1}/ports", json={"number": 1}).status_code == 404
    )
    assert authed.get(f"/api/projects/{p2}/ports").json()["total"] == 0
    assert authed.get(f"/api/projects/{p1}/ports/{uuid.uuid4()}").status_code == 404


def test_project_wide_listing_filters(authed: Api) -> None:
    pid, h1 = setup_host(authed, "web", "10.0.0.1")
    h2 = authed.post(
        f"/api/projects/{pid}/hosts", json={"name": "db", "ip_address": "10.0.0.2"}
    ).json()["id"]
    add_port(authed, pid, h1, number=22, service=SSH)
    add_port(
        authed,
        pid,
        h1,
        number=80,
        state="closed",
        service={"name": "http", "is_misconfigured": True},
    )
    add_port(
        authed,
        pid,
        h2,
        number=3306,
        protocol="tcp",
        service={"name": "mysql", "product": "MariaDB"},
    )
    add_port(authed, pid, h2, number=53, protocol="udp", state="filtered")

    def total(**params):
        return authed.get(f"/api/projects/{pid}/ports", params=params).json()["total"]

    assert total() == 4
    assert total(state="open") == 2 and total(protocol="udp") == 1 and total(host_id=h2) == 2
    assert total(outdated="true") == 1 and total(misconfigured="true") == 1
    assert total(outdated="false") == 3  # a port without service is not outdated
    assert (
        total(q="maria") == 1 and total(q="3306") == 1 and total(q="web") == 2 and total(q="%") == 0
    )
    first = authed.get(f"/api/projects/{pid}/ports", params={"q": "ssh"}).json()["items"][0]
    assert first["host_name"] == "web" and first["host_ip_address"] == "10.0.0.1"


def test_service_references_are_cleaned_and_bounded(authed: Api) -> None:
    pid, hid = setup_host(authed)
    p = add_port(
        authed,
        pid,
        hid,
        service={"name": "http", "references": [" https://a.example ", "https://a.example"]},
    )
    assert p["service"]["references"] == ["https://a.example"]  # trimmed and de-duplicated
    empty = {"name": "x", "references": [""]}
    assert (
        authed.post(
            f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": 8, "service": empty}
        ).status_code
        == 422
    )
    too_many = {"name": "x", "references": [f"r{i}" for i in range(51)]}
    assert (
        authed.post(
            f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": 9, "service": too_many}
        ).status_code
        == 422
    )
    assert (
        authed.post(
            f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": 9, "service": {"name": ""}}
        ).status_code
        == 422
    )
