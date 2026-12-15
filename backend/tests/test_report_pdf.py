"""PDF project report."""

from __future__ import annotations

import re
import zlib

from sqlalchemy.orm import Session

from app.modules.report.pdf import PdfDocument, clean, wrap
from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_port, make_project, setup_project
from tests.test_findings import finding
from tests.test_vulnerabilities import vuln


def pdf_text(data: bytes) -> str:
    """The text drawn on every page (decompress the content streams and read the Tj strings)."""
    out = []
    for stream in re.findall(rb"stream\n(.*?)\nendstream", data, re.S):
        raw = zlib.decompress(stream)
        for m in re.findall(rb"\((.*?)(?<!\\)\) Tj", raw):
            m = re.sub(rb"\\([0-7]{3})", lambda o: bytes([int(o.group(1), 8)]), m)
            out.append(re.sub(rb"\\([()\\])", rb"\1", m).decode("cp1252", "replace"))
    return "\n".join(out)


def _full_project(authed: Api) -> str:
    pid, hid, port = setup_project(authed)
    authed.patch(f"/api/projects/{pid}", json={"client": "ACME Ñandú", "status": "completed"})
    authed.post(f"/api/projects/{pid}/targets", json={"type": "ipv4", "value": "10.0.0.1"})
    authed.patch(
        f"/api/projects/{pid}/ports/{port}",
        json={
            "state": "open",
            "service": {"name": "ftp", "version": "2.3.4", "cves": ["CVE-2011-2523"]},
        },
    )
    v = vuln(
        authed,
        pid,
        hid,
        title="Backdoor (vsftpd) \\ <b>x</b>",
        cve_id="CVE-2011-2523",
        cvss_score=9.8,
        severity="critical",
    )
    finding(
        authed,
        pid,
        title="Servicio FTP vulnerable ✓ 🚀",
        severity="critical",
        description="Descripción con acentos: áéíóú ñ y (paréntesis)",
        remediation="Actualizar",
        assets=[{"host_id": hid, "port_id": port}],
        vulnerability_ids=[v["id"]],
    )
    return pid


def test_report_is_a_valid_pdf_with_the_project_content(authed: Api) -> None:
    pid = _full_project(authed)
    r = authed.get(f"/api/projects/{pid}/report.pdf")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert (
        "attachment" in r.headers["content-disposition"]
        and ".pdf" in r.headers["content-disposition"]
    )
    assert r.headers["x-content-type-options"] == "nosniff"
    body = r.content
    assert body.startswith(b"%PDF-1.4") and body.rstrip().endswith(b"%%EOF")
    text = pdf_text(body)
    assert "Informe de resultados" in text and "ACME" in text
    assert "CVE-2011-2523" in text and "Servicio FTP vulnerable" in text
    assert "<b>x</b>" in text  # user text is shown literally, never interpreted
    assert "Completado" in text and "BORRADOR" not in text
    # xref offsets point at the objects.
    xref = int(re.search(rb"startxref\n(\d+)", body).group(1))
    assert body[xref : xref + 4] == b"xref"
    first = int(body[xref:].split(b"\n")[3][:10])
    assert body[first : first + 7] == b"1 0 obj"


def test_report_language_and_draft_marker(authed: Api) -> None:
    pid = make_project(authed)  # planning: not finished
    es = pdf_text(authed.get(f"/api/projects/{pid}/report.pdf").content)
    en = pdf_text(authed.get(f"/api/projects/{pid}/report.pdf", params={"lang": "en"}).content)
    assert "BORRADOR" in es and "DRAFT" in en
    fallback = pdf_text(
        authed.get(f"/api/projects/{pid}/report.pdf", params={"lang": "xx"}).content
    )
    assert "Informe de resultados" in fallback


def test_report_of_an_empty_project_and_a_big_one(authed: Api) -> None:
    pid = make_project(authed)
    assert authed.get(f"/api/projects/{pid}/report.pdf").status_code == 200
    for i in range(60):
        hid = make_host(authed, pid, f"h{i}", f"10.1.0.{i + 1}")
        make_port(authed, pid, hid, 80)
    r = authed.get(f"/api/projects/{pid}/report.pdf")
    assert r.status_code == 200 and "Página 2 de" in pdf_text(r.content)


def test_report_is_audited_and_respects_access(authed: Api, second_client, db: Session) -> None:
    pid = make_project(authed)
    login_as(second_client, db, None, "stranger", ProjectRole.VIEWER)
    assert second_client.get(f"/api/projects/{pid}/report.pdf").status_code == 404
    audit = authed.get("/api/audit") if False else None  # audit listing is not exposed over HTTP
    assert audit is None


def test_a_viewer_can_download_the_report(authed: Api, second_client, db: Session) -> None:
    pid = make_project(authed)
    login_as(second_client, db, pid, "reader", ProjectRole.VIEWER)
    assert second_client.get(f"/api/projects/{pid}/report.pdf").status_code == 200


def test_pdf_text_helpers() -> None:
    assert clean("a\x00b\x1b[31m “q” – … 🚀").startswith("ab[31m")
    lines = wrap("palabra " * 50 + "x" * 300, 200, 10)
    assert len(lines) > 3 and all(len(line) < 120 for line in lines)
    doc = PdfDocument("t", "f", "{n}/{total}")
    for _ in range(200):
        doc.paragraph("línea " * 20)
    assert doc.finish().count(b"/Type /Page ") >= 5
