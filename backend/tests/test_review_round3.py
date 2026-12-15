"""Regressions found in review: PDF performance/layout, CVE search and validation, import."""

from __future__ import annotations

import time

from app.modules.report.pdf import PAGE_H, PdfDocument, wrap
from tests.conftest import Api
from tests.helpers import make_host, make_project
from tests.test_import_nmap_cases import IP, LAB, apply, ports, xml
from tests.test_service_cves import _port


def test_a_huge_word_without_spaces_wraps_in_linear_time() -> None:
    start = time.perf_counter()
    lines = wrap("x" * 50_000, 200, 10)
    PdfDocument("t", "f", "{n}").table(["a"], [["y" * 50_000]], [1])
    assert time.perf_counter() - start < 2
    assert len(lines) > 100 and all(line for line in lines)


def test_a_long_heading_never_leaves_the_page() -> None:
    doc = PdfDocument("t", "f", "{n}")
    doc.y = PAGE_H - 70  # almost at the bottom
    doc.heading("palabra " * 120, level=2)
    assert doc.y < PAGE_H  # it flowed onto a new page instead of running off the first
    assert len(doc._pages) >= 2


def test_cve_search_does_not_match_json_punctuation(authed: Api) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid)
    _port(authed, pid, hid)  # a service without CVEs
    hits = authed.get(f"/api/projects/{pid}/search", params={"q": "[]"}).json()
    assert all(g["kind"] != "service" for g in hits["groups"])


def test_cve_ids_must_use_ascii_digits(authed: Api) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid)
    r = authed.post(
        f"/api/projects/{pid}/hosts/{hid}/ports",
        json={
            "number": 21,
            "service": {"name": "ftp", "cves": ["CVE-\u0662\u0660\u0662\u0661-1234"]},
        },
    )
    assert r.status_code == 422


def test_a_new_version_found_by_nmap_drops_the_cves_of_the_old_one(authed: Api) -> None:
    pid = make_project(authed)
    apply(authed, pid, [IP], data=xml(LAB))
    port = ports(authed, pid, IP)[(21, "tcp")]
    authed.patch(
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
    apply(authed, pid, [IP], data=xml(LAB))  # same version: kept
    assert ports(authed, pid, IP)[(21, "tcp")]["service"]["cves"] == ["CVE-2011-2523"]
    patched = xml(LAB).replace(b'version="2.3.4"', b'version="3.0.3"')
    apply(authed, pid, [IP], data=patched)
    service = ports(authed, pid, IP)[(21, "tcp")]["service"]
    assert service["version"] == "3.0.3" and service["cves"] == []
