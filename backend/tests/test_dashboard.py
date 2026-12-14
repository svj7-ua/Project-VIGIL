from __future__ import annotations

from sqlalchemy.orm import Session

from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_project, setup_project
from tests.test_findings import finding
from tests.test_vulnerabilities import vuln


def by_key(items: list[dict]) -> dict[str, int]:
    return {i["key"]: i["count"] for i in items}


def test_empty_project_has_zero_counts_and_all_groups(authed: Api) -> None:
    pid = make_project(authed)
    d = authed.get(f"/api/projects/{pid}/dashboard").json()
    assert all(v == 0 for v in d["counts"].values())
    assert list(by_key(d["vulnerabilities_by_severity"])) == [
        "critical",
        "high",
        "medium",
        "low",
        "info",
    ]
    assert len(d["findings_by_status"]) == 6 and d["recent_assets"] == []


def test_counts_groups_and_recent_lists(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    host2 = make_host(authed, pid, "db-01", "10.0.0.2")
    authed.post(
        f"/api/projects/{pid}/hosts/{host2}/ports",
        json={"number": 22, "state": "open", "service": {"name": "ssh"}},
    )
    authed.post(f"/api/projects/{pid}/targets", json={"type": "domain", "value": "example.com"})
    authed.patch(
        f"/api/projects/{pid}/ports/{port}",
        json={"state": "open", "service": {"name": "HTTPS", "product": "nginx"}},
    )
    vuln(authed, pid, hid, severity="critical", title="A")
    vuln(authed, pid, hid, severity="critical", title="B")
    done = vuln(authed, pid, hid, severity="high", title="C")
    authed.patch(f"/api/projects/{pid}/vulnerabilities/{done['id']}", json={"status": "remediated"})
    finding(authed, pid)

    d = authed.get(f"/api/projects/{pid}/dashboard").json()
    c = d["counts"]
    assert (c["targets"], c["hosts"], c["vulnerabilities"], c["findings"]) == (1, 2, 2, 1)
    assert c["open_ports"] == 2 and c["services"] == 2
    assert {s["key"] for s in d["top_services"]} == {"https", "ssh"}
    sev = by_key(d["vulnerabilities_by_severity"])
    assert sev["critical"] == 2 and sev["high"] == 0  # remediated ones are not "active"
    assert by_key(d["vulnerabilities_by_status"])["remediated"] == 1
    assert by_key(d["findings_by_status"])["draft"] == 1
    assert d["recent_activity"] and d["recent_activity"][0]["user_name"]
    kinds = {a["kind"] for a in d["recent_assets"]}
    assert kinds == {"host", "port"}


def test_other_projects_never_leak_into_the_totals(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    vuln(authed, pid, hid)
    other = make_project(authed, "Other")
    d = authed.get(f"/api/projects/{other}/dashboard").json()
    assert d["counts"]["hosts"] == 0 and d["counts"]["vulnerabilities"] == 0
    assert d["recent_activity"] == [] or all(
        e["entity_type"] == "project" for e in d["recent_activity"]
    )


def test_access_rules(authed: Api, second_client: Api, db: Session) -> None:
    pid, _, _ = setup_project(authed)
    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)
    r = second_client.get(f"/api/projects/{pid}/dashboard")
    assert r.status_code == 404 and r.json()["error"]["code"] == "project.not_found"


def test_active_filter_matches_the_dashboard_count(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    vuln(authed, pid, hid, severity="high", title="A")
    done = vuln(authed, pid, hid, severity="high", title="B")
    fp = vuln(authed, pid, hid, severity="high", title="C")
    authed.patch(f"/api/projects/{pid}/vulnerabilities/{done['id']}", json={"status": "remediated"})
    authed.patch(
        f"/api/projects/{pid}/vulnerabilities/{fp['id']}", json={"status": "false_positive"}
    )
    d = authed.get(f"/api/projects/{pid}/dashboard").json()
    listed = authed.get(
        f"/api/projects/{pid}/vulnerabilities", params={"severity": "high", "active": "true"}
    ).json()
    assert by_key(d["vulnerabilities_by_severity"])["high"] == listed["total"] == 1
    assert authed.get(f"/api/projects/{pid}/vulnerabilities").json()["total"] == 3
