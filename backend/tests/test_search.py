from __future__ import annotations

from sqlalchemy.orm import Session

from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_project, setup_project
from tests.test_findings import finding
from tests.test_vulnerabilities import vuln


def search(authed: Api, pid: str, q: str, **params) -> dict:
    r = authed.get(f"/api/projects/{pid}/search", params={"q": q, **params})
    assert r.status_code == 200, r.text
    return {g["kind"]: g for g in r.json()["groups"]}


def test_finds_every_kind_and_links_to_the_right_page(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    authed.post(
        f"/api/projects/{pid}/targets", json={"type": "domain", "value": "needle.example.com"}
    )
    authed.patch(
        f"/api/projects/{pid}/ports/{port}",
        json={"state": "open", "service": {"name": "needle-http", "product": "nginx"}},
    )
    v = vuln(authed, pid, hid, title="Needle disclosure", cve_id="CVE-2024-11111")
    f = finding(authed, pid, title="Report: needle exposed")
    authed.post(
        f"/api/projects/{pid}/notes", json={"body": "a needle in a haystack", "port_id": port}
    )
    authed.post(
        f"/api/projects/{pid}/notes",
        json={"body": "needle for the vuln", "vulnerability_id": v["id"]},
    )

    groups = search(authed, pid, "NEEDLE")
    assert set(groups) == {"target", "service", "vulnerability", "finding", "note"}
    assert groups["vulnerability"]["items"][0]["link_id"] == v["id"]
    assert groups["vulnerability"]["items"][0]["severity"]
    assert groups["finding"]["items"][0]["link_id"] == f["id"]
    svc = groups["service"]["items"][0]
    assert (
        svc["link_kind"] == "host" and svc["link_id"] == hid and svc["detail"].endswith(":443/tcp")
    )
    kinds = {n["link_kind"] for n in groups["note"]["items"]}
    assert kinds == {"host", "vulnerability"}  # a port note links to its host


def test_by_cve_and_ip(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    vuln(authed, pid, hid, cve_id="CVE-2023-38408")
    assert "vulnerability" in search(authed, pid, "2023-38408")
    assert search(authed, pid, "10.0.0.1")["host"]["items"][0]["link_id"] == hid


def test_like_wildcards_are_literal_and_short_queries_rejected(authed: Api) -> None:
    pid = make_project(authed)
    make_host(authed, pid, "plain", "10.1.0.1")
    make_host(authed, pid, "100%_real", "10.1.0.2")
    assert search(authed, pid, "%_")["host"]["total"] == 1
    assert search(authed, pid, "0%")["host"]["items"][0]["title"] == "100%_real"
    assert authed.get(f"/api/projects/{pid}/search", params={"q": "a"}).status_code == 422
    assert authed.get(f"/api/projects/{pid}/search", params={"q": "   "}).json()["groups"] == []
    assert authed.get(f"/api/projects/{pid}/search", params={"q": " a "}).json()["groups"] == []


def test_limit_and_total(authed: Api) -> None:
    pid = make_project(authed)
    for i in range(5):
        make_host(authed, pid, f"srv-{i}", f"10.2.0.{i + 1}")
    g = search(authed, pid, "srv", limit=2)["host"]
    assert g["total"] == 5 and len(g["items"]) == 2


def test_results_stay_inside_the_project_and_access_is_enforced(
    authed: Api, second_client: Api, db: Session
) -> None:
    pid, hid, _ = setup_project(authed)
    vuln(authed, pid, hid, title="secret finding")
    other = make_project(authed, "Other")
    assert search(authed, other, "secret") == {}

    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)
    r = second_client.get(f"/api/projects/{pid}/search", params={"q": "secret"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "project.not_found"


def test_service_notes_link_to_their_host(authed: Api, db: Session) -> None:
    import uuid

    from app.modules.notes.models import Note

    pid, hid, port = setup_project(authed)
    authed.patch(f"/api/projects/{pid}/ports/{port}", json={"service": {"name": "ssh"}})
    svc = db.scalar(select_service(port))
    db.add(Note(project_id=uuid.UUID(pid), body="default credentials", service_id=svc))
    db.commit()
    hit = search(authed, pid, "credentials")["note"]["items"][0]
    assert hit["link_kind"] == "host" and hit["link_id"] == hid


def select_service(port: str):
    import uuid

    from sqlalchemy import select

    from app.modules.ports.models import Service

    return select(Service.id).where(Service.port_id == uuid.UUID(port))
