"""CVE ids recorded on a service."""

from __future__ import annotations

from tests.conftest import Api
from tests.helpers import make_host, make_project


def _port(authed: Api, pid: str, hid: str, cves: list[str] | None = None) -> dict:
    r = authed.post(
        f"/api/projects/{pid}/hosts/{hid}/ports",
        json={
            "number": 21,
            "state": "open",
            "service": {"name": "ftp", "product": "vsftpd", "version": "2.3.4", "cves": cves or []},
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_cves_are_normalised_deduplicated_and_returned(authed: Api) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid)
    port = _port(authed, pid, hid, ["cve-2011-2523", " CVE-2011-2523 ", "CVE-2010-4221"])
    assert port["service"]["cves"] == ["CVE-2011-2523", "CVE-2010-4221"]


def test_an_invalid_cve_is_rejected(authed: Api) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid)
    r = authed.post(
        f"/api/projects/{pid}/hosts/{hid}/ports",
        json={"number": 21, "service": {"name": "ftp", "cves": ["not-a-cve"]}},
    )
    assert r.status_code == 422


def test_cves_can_be_edited_and_are_searchable_and_exported(authed: Api) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid)
    port = _port(authed, pid, hid)
    assert port["service"]["cves"] == []
    r = authed.patch(
        f"/api/projects/{pid}/ports/{port['id']}",
        json={
            "service": {
                "name": "ftp",
                "product": "vsftpd",
                "version": "2.3.4",
                "cves": ["CVE-2011-2523"],
            }
        },
    )
    assert r.status_code == 200 and r.json()["service"]["cves"] == ["CVE-2011-2523"]

    hits = authed.get(f"/api/projects/{pid}/search", params={"q": "CVE-2011-2523"}).json()
    assert any(g["kind"] == "service" and g["total"] >= 1 for g in hits["groups"])
    csv = authed.get(f"/api/projects/{pid}/export/ports.csv").text
    assert "cves" in csv.splitlines()[0] and "CVE-2011-2523" in csv
