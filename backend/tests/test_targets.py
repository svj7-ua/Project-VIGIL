from __future__ import annotations

import pytest

from app.shared.enums import TargetType
from app.shared.validators import normalize_cve, normalize_cwe, normalize_target
from tests.conftest import Api


@pytest.mark.parametrize(
    ("type_", "raw", "expected"),
    [
        (TargetType.IPV4, " 10.0.0.1 ", "10.0.0.1"),
        (TargetType.IPV6, "2001:0DB8:0000:0000:0000:0000:0000:0001", "2001:db8::1"),
        (TargetType.CIDR, "10.0.0.5/24", "10.0.0.0/24"),
        (TargetType.CIDR, "2001:db8::/32", "2001:db8::/32"),
        (TargetType.DOMAIN, "Example.COM.", "example.com"),
        (TargetType.HOSTNAME, "Web-01", "web-01"),
        (TargetType.HOSTNAME, "db.internal", "db.internal"),
        (TargetType.URL, "https://example.com:8443/app?x=1", "https://example.com:8443/app?x=1"),
    ],
)
def test_normalize_valid(type_: TargetType, raw: str, expected: str) -> None:
    assert normalize_target(type_, raw) == expected


@pytest.mark.parametrize(
    ("type_", "raw", "code"),
    [
        (TargetType.IPV4, "999.1.1.1", "validation.ip_invalid"),
        (TargetType.IPV4, "2001:db8::1", "validation.ip_version_mismatch"),
        (TargetType.IPV6, "10.0.0.1", "validation.ip_version_mismatch"),
        (TargetType.CIDR, "10.0.0.0/33", "validation.cidr_invalid"),
        (TargetType.DOMAIN, "localhost", "validation.domain_invalid"),  # needs a dot
        (TargetType.DOMAIN, "-bad.example.com", "validation.domain_invalid"),
        (TargetType.DOMAIN, "exa mple.com", "validation.domain_invalid"),
        (TargetType.DOMAIN, "10.0.0.1", "validation.domain_invalid"),  # an IP is not a domain
        (TargetType.DOMAIN, "example.123", "validation.domain_invalid"),  # numeric TLD
        (TargetType.HOSTNAME, "192.168.1.10", "validation.hostname_invalid"),
        (TargetType.HOSTNAME, "under_score", "validation.hostname_invalid"),
        (TargetType.URL, "ftp://example.com", "validation.url_invalid"),
        (TargetType.URL, "javascript:alert(1)", "validation.url_invalid"),
        (TargetType.URL, "https://", "validation.url_invalid"),
        (TargetType.URL, "https://example.com:notaport", "validation.url_invalid"),
    ],
)
def test_normalize_invalid(type_: TargetType, raw: str, code: str) -> None:
    with pytest.raises(ValueError, match=code):
        normalize_target(type_, raw)


def test_cve_cwe() -> None:
    assert normalize_cve(" cve-2024-12345 ") == "CVE-2024-12345"
    assert normalize_cwe("cwe-79") == "CWE-79"
    for bad in ("CVE-24-1", "CVE-2024-123", "foo"):
        with pytest.raises(ValueError, match="validation.cve_invalid"):
            normalize_cve(bad)


def _project(authed: Api, name="P") -> str:
    return authed.post("/api/projects", json={"name": name, "start_date": "2026-01-01"}).json()[
        "id"
    ]


def test_target_crud_and_normalisation(authed: Api) -> None:
    pid = _project(authed)
    r = authed.post(
        f"/api/projects/{pid}/targets",
        json={"type": "cidr", "value": "10.0.0.5/24", "label": " LAN ", "description": "office"},
    )
    assert r.status_code == 201
    t = r.json()
    assert t["value"] == "10.0.0.0/24" and t["label"] == "LAN" and t["in_scope"] is True

    r = authed.patch(
        f"/api/projects/{pid}/targets/{t['id']}", json={"in_scope": False, "label": ""}
    )
    assert r.json()["in_scope"] is False and r.json()["label"] is None

    assert authed.get(f"/api/projects/{pid}/targets/{t['id']}").status_code == 200
    assert authed.delete(f"/api/projects/{pid}/targets/{t['id']}").status_code == 204
    assert authed.get(f"/api/projects/{pid}/targets/{t['id']}").status_code == 404


def test_target_validation_error_has_code_and_type(authed: Api) -> None:
    pid = _project(authed)
    r = authed.post(f"/api/projects/{pid}/targets", json={"type": "ipv4", "value": "nope"})
    assert r.status_code == 422
    assert r.json()["error"] == {"code": "validation.ip_invalid", "params": {"target_type": "ipv4"}}


def test_changing_type_revalidates_value(authed: Api) -> None:
    pid = _project(authed)
    t = authed.post(
        f"/api/projects/{pid}/targets", json={"type": "ipv4", "value": "10.0.0.1"}
    ).json()
    r = authed.patch(f"/api/projects/{pid}/targets/{t['id']}", json={"type": "domain"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation.domain_invalid"


def test_duplicate_targets_conflict_even_after_normalisation(authed: Api) -> None:
    pid = _project(authed)
    assert (
        authed.post(
            f"/api/projects/{pid}/targets", json={"type": "domain", "value": "example.com"}
        ).status_code
        == 201
    )
    r = authed.post(
        f"/api/projects/{pid}/targets", json={"type": "domain", "value": "EXAMPLE.com."}
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "target.duplicate"
    # Same value in another project is fine.
    other = _project(authed, "Q")
    assert (
        authed.post(
            f"/api/projects/{other}/targets", json={"type": "domain", "value": "example.com"}
        ).status_code
        == 201
    )


def test_target_of_another_project_is_not_reachable(authed: Api) -> None:
    a, b = _project(authed, "A"), _project(authed, "B")
    t = authed.post(f"/api/projects/{a}/targets", json={"type": "ipv4", "value": "10.0.0.1"}).json()
    assert authed.get(f"/api/projects/{b}/targets/{t['id']}").status_code == 404
    assert (
        authed.patch(f"/api/projects/{b}/targets/{t['id']}", json={"label": "x"}).status_code == 404
    )
    assert authed.delete(f"/api/projects/{b}/targets/{t['id']}").status_code == 404


def test_target_list_filters_and_pagination(authed: Api) -> None:
    pid = _project(authed)
    for i in range(5):
        authed.post(
            f"/api/projects/{pid}/targets", json={"type": "ipv4", "value": f"10.0.0.{i + 1}"}
        )
    authed.post(
        f"/api/projects/{pid}/targets",
        json={"type": "domain", "value": "a_b.example.com".replace("_", "-"), "in_scope": False},
    )

    page = authed.get(f"/api/projects/{pid}/targets", params={"limit": 2, "offset": 0}).json()
    assert page["total"] == 6 and len(page["items"]) == 2 and page["limit"] == 2
    assert (
        authed.get(f"/api/projects/{pid}/targets", params={"type": "domain"}).json()["total"] == 1
    )
    assert (
        authed.get(f"/api/projects/{pid}/targets", params={"in_scope": "false"}).json()["total"]
        == 1
    )
    assert authed.get(f"/api/projects/{pid}/targets", params={"q": "10.0.0.3"}).json()["total"] == 1
    assert authed.get(f"/api/projects/{pid}/targets", params={"limit": 9999}).status_code == 422
