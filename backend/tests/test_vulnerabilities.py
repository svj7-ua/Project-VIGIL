from __future__ import annotations

from sqlalchemy.orm import Session

from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_port, make_project, setup_project


def vuln(authed: Api, pid: str, hid: str, **over) -> dict:
    body = {"host_id": hid, "title": "SQL injection", "severity": "high", **over}
    r = authed.post(f"/api/projects/{pid}/vulnerabilities", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_create_and_read_with_display_fields(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    v = vuln(
        authed,
        pid,
        hid,
        port_id=port,
        cve_id="cve-2024-1234",
        cwe_id="cwe-89",
        cvss_score=8.84,
        cvss_vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        references=["https://nvd.nist.gov/x", "https://nvd.nist.gov/x"],
    )
    assert v["cve_id"] == "CVE-2024-1234" and v["cwe_id"] == "CWE-89"
    assert v["cvss_score"] == 8.8  # one decimal
    assert v["references"] == ["https://nvd.nist.gov/x"]  # de-duplicated
    assert v["status"] == "open" and v["host_name"] == "web-01" and v["port_number"] == 443
    assert authed.get(f"/api/projects/{pid}/vulnerabilities/{v['id']}").json()["id"] == v["id"]


def test_field_validation(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    url = f"/api/projects/{pid}/vulnerabilities"
    base = {"host_id": hid, "title": "x", "severity": "low"}
    for bad in (
        {"cve_id": "CVE-1"},
        {"cwe_id": "89"},
        {"cvss_score": 10.1},
        {"cvss_score": -1},
        {"cvss_vector": "not a vector"},
        {"severity": "urgent"},
        {"title": "   "},
        {"discovered_at": "2026-01-01T00:00:00"},  # naive datetime
        {"references": [""]},
    ):
        assert authed.post(url, json={**base, **bad}).status_code == 422, bad


def test_host_and_port_must_belong_to_the_project_and_each_other(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    other_pid = make_project(authed, "Other")
    other_host = make_host(authed, other_pid)
    other_port = make_port(authed, other_pid, other_host)
    host2 = make_host(authed, pid, "db-01", "10.0.0.2")
    url = f"/api/projects/{pid}/vulnerabilities"
    base = {"title": "x", "severity": "low"}

    r = authed.post(url, json={**base, "host_id": other_host})
    assert r.status_code == 404 and r.json()["error"]["code"] == "host.not_found"
    r = authed.post(url, json={**base, "host_id": hid, "port_id": other_port})
    assert r.status_code == 404 and r.json()["error"]["code"] == "port.not_found"
    # A port of another host in the same project is also refused.
    r = authed.post(url, json={**base, "host_id": host2, "port_id": port})
    assert r.status_code == 404 and r.json()["error"]["code"] == "port.not_found"


def test_update_tracks_changes_and_revalidates_assets(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    host2 = make_host(authed, pid, "db-01", "10.0.0.2")
    v = vuln(authed, pid, hid, port_id=port)
    url = f"/api/projects/{pid}/vulnerabilities/{v['id']}"

    r = authed.patch(url, json={"status": "confirmed", "severity": "critical", "cve_id": None})
    assert r.status_code == 200
    assert r.json()["status"] == "confirmed" and r.json()["severity"] == "critical"

    # Moving to another host drops the old port (it would not belong to the new host).
    r = authed.patch(url, json={"host_id": host2})
    assert r.status_code == 200 and r.json()["port_id"] is None and r.json()["host_id"] == host2
    # Clearing the port keeps the host.
    assert authed.patch(url, json={"port_id": None}).json()["host_id"] == host2
    # Pointing at a port of a different host is refused.
    assert authed.patch(url, json={"port_id": port}).status_code == 404
    # Required fields cannot be nulled.
    assert authed.patch(url, json={"title": None}).json()["title"] == "SQL injection"

    events = authed.get(f"/api/projects/{pid}/activity?entity_type=vulnerability")
    if events.status_code == 200:  # activity endpoint arrives later in the phase
        assert {e["action"] for e in events.json()["items"]} >= {"created", "updated"}


def test_filters_search_and_sort(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    host2 = make_host(authed, pid, "db-01", "10.0.0.2")
    vuln(authed, pid, hid, title="Low thing", severity="low")
    vuln(authed, pid, hid, title="Crit RCE", severity="critical", cve_id="CVE-2024-0001")
    vuln(authed, pid, host2, title="Medium 100%", severity="medium", status="confirmed")
    vuln(authed, pid, hid, port_id=port, title="High on port", severity="high")
    url = f"/api/projects/{pid}/vulnerabilities"

    titles = [x["title"] for x in authed.get(url).json()["items"]]
    assert titles == ["Crit RCE", "High on port", "Medium 100%", "Low thing"]  # by severity
    assert authed.get(f"{url}?severity=critical").json()["total"] == 1
    assert authed.get(f"{url}?status=confirmed").json()["items"][0]["title"] == "Medium 100%"
    assert authed.get(f"{url}?host_id={host2}").json()["total"] == 1
    assert authed.get(f"{url}?port_id={port}").json()["total"] == 1
    assert authed.get(f"{url}?cve=cve-2024-0001").json()["total"] == 1
    assert authed.get(f"{url}?q=crit").json()["total"] == 1
    assert authed.get(f"{url}?q=%25").json()["total"] == 1  # LIKE wildcards are literal
    assert authed.get(f"{url}?sort=title").json()["items"][0]["title"] == "Crit RCE"
    assert authed.get(f"{url}?sort=bogus").status_code == 422
    assert authed.get(f"{url}?limit=2&offset=2").json()["items"][0]["title"] == "Medium 100%"


def test_delete_and_missing(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    v = vuln(authed, pid, hid)
    url = f"/api/projects/{pid}/vulnerabilities/{v['id']}"
    assert authed.delete(url).status_code == 204
    r = authed.get(url)
    assert r.status_code == 404 and r.json()["error"]["code"] == "vulnerability.not_found"


def test_deleting_the_port_keeps_the_vulnerability_on_the_host(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    v = vuln(authed, pid, hid, port_id=port)
    authed.delete(f"/api/projects/{pid}/ports/{port}")
    got = authed.get(f"/api/projects/{pid}/vulnerabilities/{v['id']}").json()
    assert got["port_id"] is None and got["host_id"] == hid


def test_no_access_across_projects_and_viewer_is_read_only(
    authed: Api, second_client: Api, db: Session
) -> None:
    pid, hid, _ = setup_project(authed)
    v = vuln(authed, pid, hid)
    url = f"/api/projects/{pid}/vulnerabilities"

    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)  # not a member
    for r in (
        second_client.get(url),
        second_client.get(f"{url}/{v['id']}"),
        second_client.post(url, json={"host_id": hid, "title": "x", "severity": "low"}),
        second_client.patch(f"{url}/{v['id']}", json={"title": "x"}),
        second_client.delete(f"{url}/{v['id']}"),
    ):
        assert r.status_code == 404 and r.json()["error"]["code"] == "project.not_found"

    # The same id under another project that the user does own is not found either (IDOR).
    mine = make_project(second_client, "Mine")
    assert second_client.get(f"/api/projects/{mine}/vulnerabilities/{v['id']}").status_code == 404
    assert (
        second_client.patch(
            f"/api/projects/{mine}/vulnerabilities/{v['id']}", json={"title": "x"}
        ).status_code
        == 404
    )

    login_as(second_client, db, pid, "bob", ProjectRole.VIEWER)
    assert second_client.get(f"{url}/{v['id']}").status_code == 200
    r = second_client.patch(f"{url}/{v['id']}", json={"title": "x"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "project.insufficient_role"
