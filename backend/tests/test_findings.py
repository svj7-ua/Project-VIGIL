from __future__ import annotations

from sqlalchemy.orm import Session

from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_port, make_project, setup_project
from tests.test_vulnerabilities import vuln


def finding(authed: Api, pid: str, **over) -> dict:
    body = {"title": "Weak TLS configuration", "severity": "medium", **over}
    r = authed.post(f"/api/projects/{pid}/findings", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_create_with_assets_and_vulnerabilities(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    host2 = make_host(authed, pid, "db-01", "10.0.0.2")
    v1 = vuln(authed, pid, hid, severity="low", title="B vuln")
    v2 = vuln(authed, pid, hid, severity="critical", title="A vuln")
    f = finding(
        authed,
        pid,
        references=["https://x.test/a", "https://x.test/a"],
        assets=[
            {"host_id": hid},
            {"host_id": hid, "port_id": port},
            {"host_id": hid, "port_id": port},  # duplicate collapses
            {"host_id": host2},
        ],
        vulnerability_ids=[v1["id"], v2["id"], v1["id"]],
    )
    assert f["status"] == "draft" and f["references"] == ["https://x.test/a"]
    assert len(f["assets"]) == 3
    assert {(a["host_name"], a["port_number"]) for a in f["assets"]} == {
        ("web-01", None),
        ("web-01", 443),
        ("db-01", None),
    }
    assert [v["title"] for v in f["vulnerabilities"]] == ["A vuln", "B vuln"]  # by severity
    # The vulnerability sees the finding.
    assert (
        authed.get(f"/api/projects/{pid}/vulnerabilities/{v1['id']}").json()["finding_count"] == 1
    )


def test_cross_project_and_cross_host_references_are_rejected(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    other = make_project(authed, "Other")
    other_host = make_host(authed, other)
    other_port = make_port(authed, other, other_host)
    other_vuln = vuln(authed, other, other_host)
    host2 = make_host(authed, pid, "db-01", "10.0.0.2")
    url = f"/api/projects/{pid}/findings"
    base = {"title": "x", "severity": "low"}

    for assets, code in [
        ([{"host_id": other_host}], "host.not_found"),
        ([{"host_id": hid, "port_id": other_port}], "port.not_found"),
        ([{"host_id": host2, "port_id": port}], "port.not_found"),  # port of another host
    ]:
        r = authed.post(url, json={**base, "assets": assets})
        assert r.status_code == 404 and r.json()["error"]["code"] == code
    r = authed.post(url, json={**base, "vulnerability_ids": [other_vuln["id"]]})
    assert r.status_code == 404 and r.json()["error"]["code"] == "vulnerability.not_found"
    # A failed create leaves nothing behind.
    assert authed.get(url).json()["total"] == 0


def test_update_replaces_sets_only_when_sent(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    v1 = vuln(authed, pid, hid, title="one")
    v2 = vuln(authed, pid, hid, title="two")
    f = finding(authed, pid, assets=[{"host_id": hid}], vulnerability_ids=[v1["id"]])
    url = f"/api/projects/{pid}/findings/{f['id']}"

    r = authed.patch(url, json={"status": "confirmed", "impact": "Data exposure"})
    assert r.json()["status"] == "confirmed" and len(r.json()["assets"]) == 1  # untouched
    assert len(r.json()["vulnerabilities"]) == 1

    r = authed.patch(
        url,
        json={"assets": [{"host_id": hid, "port_id": port}], "vulnerability_ids": [v2["id"]]},
    )
    assert [a["port_number"] for a in r.json()["assets"]] == [443]
    assert [v["title"] for v in r.json()["vulnerabilities"]] == ["two"]

    r = authed.patch(url, json={"assets": [], "vulnerability_ids": []})
    assert r.json()["assets"] == [] and r.json()["vulnerabilities"] == []
    assert authed.patch(url, json={"title": None}).json()["title"] == f["title"]
    assert authed.patch(url, json={"assets": [{"host_id": port}]}).status_code == 404


def test_filters_and_sorting(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    host2 = make_host(authed, pid, "db-01", "10.0.0.2")
    v = vuln(authed, pid, hid)
    finding(authed, pid, title="Low one", severity="low")
    finding(authed, pid, title="Crit one", severity="critical", assets=[{"host_id": hid}])
    finding(
        authed,
        pid,
        title="Med one",
        status="open",
        assets=[{"host_id": host2}],
        vulnerability_ids=[v["id"]],
    )
    url = f"/api/projects/{pid}/findings"
    assert [x["title"] for x in authed.get(url).json()["items"]] == [
        "Crit one",
        "Med one",
        "Low one",
    ]
    assert authed.get(f"{url}?severity=low").json()["total"] == 1
    assert authed.get(f"{url}?status=open").json()["total"] == 1
    assert authed.get(f"{url}?host_id={hid}").json()["items"][0]["title"] == "Crit one"
    assert authed.get(f"{url}?vulnerability_id={v['id']}").json()["items"][0]["title"] == "Med one"
    assert authed.get(f"{url}?q=crit").json()["total"] == 1
    assert authed.get(f"{url}?sort=title").json()["items"][0]["title"] == "Crit one"


def test_deleting_host_port_or_vulnerability_cleans_the_links(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    v = vuln(authed, pid, hid)
    f = finding(
        authed, pid, assets=[{"host_id": hid, "port_id": port}], vulnerability_ids=[v["id"]]
    )
    furl = f"/api/projects/{pid}/findings/{f['id']}"
    authed.delete(f"/api/projects/{pid}/ports/{port}")
    assert authed.get(furl).json()["assets"] == []  # the port row goes, not "the whole host"
    authed.delete(f"/api/projects/{pid}/vulnerabilities/{v['id']}")
    assert authed.get(furl).json()["vulnerabilities"] == []
    assert authed.delete(furl).status_code == 204
    assert authed.get(furl).json()["error"]["code"] == "finding.not_found"


def test_authorization(authed: Api, second_client: Api, db: Session) -> None:
    pid, hid, _ = setup_project(authed)
    f = finding(authed, pid)
    url = f"/api/projects/{pid}/findings"
    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)
    for r in (
        second_client.get(url),
        second_client.get(f"{url}/{f['id']}"),
        second_client.post(url, json={"title": "x", "severity": "low"}),
        second_client.patch(f"{url}/{f['id']}", json={"title": "x"}),
        second_client.delete(f"{url}/{f['id']}"),
    ):
        assert r.status_code == 404 and r.json()["error"]["code"] == "project.not_found"
    mine = make_project(second_client, "Mine")
    assert second_client.get(f"/api/projects/{mine}/findings/{f['id']}").status_code == 404

    login_as(second_client, db, pid, "bob", ProjectRole.VIEWER)
    assert second_client.get(f"{url}/{f['id']}").status_code == 200
    assert second_client.delete(f"{url}/{f['id']}").status_code == 403
