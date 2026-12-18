"""Builds the project report from the database (read-only; every query filters by project)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.findings.models import (
    Evidence,
    Finding,
    FindingAsset,
    finding_vulnerabilities,
)
from app.modules.hosts.models import Host
from app.modules.journal.models import JournalEntry
from app.modules.ports.models import Port, Service
from app.modules.projects.models import Project
from app.modules.report.pdf import ACCENT, MUTED, PdfDocument
from app.modules.report.texts import TEXTS, lookup
from app.modules.targets.models import Target
from app.modules.vulnerabilities.models import Vulnerability
from app.shared.enums import PortState, ProjectStatus, Severity

_SEVERITY_ORDER = [
    s.value
    for s in (Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO)
]
_SEVERITY_COLOR = {
    "critical": (0.77, 0.12, 0.23),
    "high": (0.72, 0.33, 0.06),
    "medium": (0.56, 0.43, 0.0),
    "low": (0.09, 0.4, 0.68),
    "info": (0.33, 0.39, 0.43),
}
_FINISHED = (ProjectStatus.COMPLETED, ProjectStatus.ARCHIVED)
_EVIDENCE_TEXT_LIMIT = 1500


def _rank(severity: str) -> int:
    return _SEVERITY_ORDER.index(severity) if severity in _SEVERITY_ORDER else len(_SEVERITY_ORDER)


def _val(value) -> str:
    return getattr(value, "value", value) or ""


def _asset_label(host: Host, port: Port | None) -> str:
    where = host.ip_address or host.hostname or ""
    label = f"{host.name} ({where})" if where and where != host.name else host.name
    return f"{label}:{port.number}/{_val(port.protocol)}" if port else label


def build_report(db: Session, project: Project, lang: str) -> bytes:
    tx = TEXTS[lang]
    pid = project.id
    doc = PdfDocument(f"{project.name} - {tx['report']}", tx["footer"], tx["page"])

    hosts = list(
        db.scalars(select(Host).where(Host.project_id == pid).order_by(Host.name, Host.id))
    )
    host_by_id = {h.id: h for h in hosts}
    ports = list(
        db.scalars(select(Port).join(Host, Host.id == Port.host_id).where(Host.project_id == pid))
    )
    port_by_id = {p.id: p for p in ports}
    services = {
        s.port_id: s
        for s in db.scalars(
            select(Service)
            .join(Port, Port.id == Service.port_id)
            .join(Host, Host.id == Port.host_id)
            .where(Host.project_id == pid)
        )
    }
    vulns = sorted(
        db.scalars(select(Vulnerability).where(Vulnerability.project_id == pid)),
        key=lambda v: (_rank(_val(v.severity)), -(v.cvss_score or 0), v.title.lower()),
    )
    findings = sorted(
        db.scalars(select(Finding).where(Finding.project_id == pid)),
        key=lambda f: (_rank(_val(f.severity)), f.title.lower()),
    )
    targets = list(
        db.scalars(
            select(Target).where(Target.project_id == pid).order_by(Target.type, Target.value)
        )
    )

    # ---- cover -------------------------------------------------------------------------
    doc.spacer(120)
    doc.paragraph("VIGIL", size=14, font="F2", color=ACCENT, gap=2)
    doc.paragraph(tx["report"], size=11, color=MUTED, gap=14)
    doc.paragraph(project.name, size=26, font="F2", gap=18)
    period = project.start_date.isoformat() + (
        f"  ->  {project.end_date.isoformat()}" if project.end_date else ""
    )
    doc.key_values(
        [
            (tx["client"], project.client or "-"),
            (tx["period"], period),
            (tx["status"], lookup(lang, "project_status", _val(project.status))),
            (tx["generated"], datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")),
        ]
    )
    if project.status not in _FINISHED:
        doc.spacer(14)
        doc.paragraph(tx["draft"], size=11, font="F2", color=_SEVERITY_COLOR["high"])
    if project.description.strip():
        doc.spacer(16)
        doc.paragraph(project.description, size=10)
    doc.new_page()

    # ---- 1. summary --------------------------------------------------------------------
    open_ports = sum(1 for p in ports if p.state == PortState.OPEN)
    doc.heading(tx["summary"])
    doc.paragraph(
        tx["summary_text"].format(
            vulns=len(vulns), findings=len(findings), hosts=len(hosts), open_ports=open_ports
        )
    )
    vuln_counts = {s: 0 for s in _SEVERITY_ORDER}
    finding_counts = {s: 0 for s in _SEVERITY_ORDER}
    for v in vulns:
        vuln_counts[_val(v.severity)] = vuln_counts.get(_val(v.severity), 0) + 1
    for f in findings:
        finding_counts[_val(f.severity)] = finding_counts.get(_val(f.severity), 0) + 1
    doc.table(
        [tx["severity"], tx["vulns"], tx["findings"]],
        [
            [
                (lookup(lang, "severities", s), _SEVERITY_COLOR[s]),
                str(vuln_counts[s]),
                str(finding_counts[s]),
            ]
            for s in _SEVERITY_ORDER
        ],
        [3, 2, 2],
        size=9.5,
    )

    # ---- 2. scope ----------------------------------------------------------------------
    doc.heading(tx["scope"])
    if targets:
        doc.table(
            [tx["type"], tx["target"], ""],
            [
                [
                    _val(t.type),
                    t.value + (f" - {t.label}" if t.label else ""),
                    tx["in_scope"] if t.in_scope else (tx["out_scope"], _SEVERITY_COLOR["high"]),
                ]
                for t in targets
            ],
            [1.2, 5, 1.8],
        )
    else:
        doc.paragraph(tx["no_scope"], color=MUTED)

    # ---- 3. findings -------------------------------------------------------------------
    doc.heading(tx["findings_h"])
    if not findings:
        doc.paragraph(tx["no_findings"], color=MUTED)
    vuln_by_id = {v.id: v for v in vulns}
    linked: dict[uuid.UUID, list[uuid.UUID]] = {}
    for fid, vid in db.execute(
        select(finding_vulnerabilities.c.finding_id, finding_vulnerabilities.c.vulnerability_id)
        .join(Finding, Finding.id == finding_vulnerabilities.c.finding_id)
        .where(Finding.project_id == pid)
    ):
        linked.setdefault(fid, []).append(vid)
    assets: dict[uuid.UUID, list[FindingAsset]] = {}
    for a in db.scalars(
        select(FindingAsset)
        .join(Finding, Finding.id == FindingAsset.finding_id)
        .where(Finding.project_id == pid)
    ):
        assets.setdefault(a.finding_id, []).append(a)
    evidence: dict[uuid.UUID, list[Evidence]] = {}
    for e in db.scalars(
        select(Evidence)
        .where(Evidence.project_id == pid, Evidence.finding_id.is_not(None))
        .order_by(Evidence.created_at)
    ):
        evidence.setdefault(e.finding_id, []).append(e)  # type: ignore[arg-type]

    for number, f in enumerate(findings, start=1):
        sev = _val(f.severity)
        doc.heading(f"3.{number} {f.title}", level=2)
        doc.paragraph(
            f"{lookup(lang, 'severities', sev)}  |  "
            f"{lookup(lang, 'finding_status', _val(f.status))}",
            size=9.5,
            font="F2",
            color=_SEVERITY_COLOR.get(sev, MUTED),
            gap=4,
        )
        doc.labelled(tx["description"], f.description)
        doc.labelled(tx["technical"], f.technical_details)
        doc.labelled(tx["impact"], f.impact)
        doc.labelled(tx["steps"], f.reproduction_steps)
        doc.labelled(tx["remediation"], f.remediation)
        labels = []
        for a in assets.get(f.id, []):
            host = host_by_id.get(a.host_id)
            if host:
                labels.append(_asset_label(host, port_by_id.get(a.port_id) if a.port_id else None))
        doc.labelled(tx["assets"], "\n".join(sorted(labels)))
        related = [vuln_by_id[v] for v in linked.get(f.id, []) if v in vuln_by_id]
        doc.labelled(
            tx["related"],
            "\n".join(f"{v.cve_id + ' - ' if v.cve_id else ''}{v.title}" for v in related),
        )
        evid = []
        for e in evidence.get(f.id, []):
            line = f"[{tx[_val(e.kind)]}] {e.title}"
            if _val(e.kind) == "text" and e.content:
                line += (
                    "\n"
                    + e.content[:_EVIDENCE_TEXT_LIMIT]
                    + (" ..." if len(e.content) > _EVIDENCE_TEXT_LIMIT else "")
                )
            evid.append(line)
        doc.labelled(tx["evidence"], "\n\n".join(evid))
        doc.labelled(tx["references"], "\n".join(f.references))
        doc.rule()

    # ---- 4. vulnerabilities ------------------------------------------------------------
    doc.heading(tx["vulns_h"])
    if vulns:
        rows = []
        for v in vulns:
            host = host_by_id.get(v.host_id)
            where = (
                _asset_label(host, port_by_id.get(v.port_id) if v.port_id else None) if host else ""
            )
            sev = _val(v.severity)
            rows.append(
                [
                    (lookup(lang, "severities", sev), _SEVERITY_COLOR.get(sev, MUTED)),
                    v.title,
                    v.cve_id or "-",
                    "-" if v.cvss_score is None else f"{v.cvss_score:.1f}",
                    where,
                ]
            )
        doc.table(
            [tx["severity"], tx["title"], "CVE", "CVSS", tx["host"]],
            rows,
            [1.6, 4, 2.2, 1, 3.4],
            size=8,
        )
    else:
        doc.paragraph(tx["no_vulns"], color=MUTED)

    # ---- 5. inventory ------------------------------------------------------------------
    doc.heading(tx["inventory"])
    if not hosts:
        doc.paragraph(tx["no_hosts"], color=MUTED)
    ports_by_host: dict[uuid.UUID, list[Port]] = {}
    for p in ports:
        ports_by_host.setdefault(p.host_id, []).append(p)
    for h in hosts:
        os_text = " ".join(x for x in (h.os_name, h.os_version) if x)
        doc.heading(
            _asset_label(h, None) + (f" - {os_text}" if os_text else ""),
            level=3,
        )
        host_ports = sorted(ports_by_host.get(h.id, []), key=lambda p: (_val(p.protocol), p.number))
        if not host_ports:
            doc.paragraph(tx["no_ports"], size=9, color=MUTED)
            continue
        rows = []
        for p in host_ports:
            s = services.get(p.id)
            svc = " ".join(x for x in (s.name, s.product, s.version) if x) if s else "-"
            flags = [tx["outdated"]] if s and s.is_outdated else []
            flags += [tx["misconfigured"]] if s and s.is_misconfigured else []
            extra = ", ".join([*flags, *(s.cves if s else [])])
            rows.append(
                [
                    f"{p.number}/{_val(p.protocol)}",
                    lookup(lang, "port_states", _val(p.state)),
                    svc + (f"  [{extra}]" if extra else ""),
                ]
            )
        doc.table([tx["port"], tx["state"], tx["service"]], rows, [1.4, 1.4, 7], size=8)

    # ---- 6. notes ----------------------------------------------------------------------
    if project.general_notes.strip():
        doc.heading(tx["notes"])
        doc.paragraph(project.general_notes)

    # ---- 7. journal (command output and credentials are left out) ----------------------
    entries = list(
        db.scalars(
            select(JournalEntry)
            .where(JournalEntry.project_id == pid)
            .order_by(JournalEntry.occurred_at, JournalEntry.id)
        )
    )
    if entries:
        doc.heading(tx["journal"])
        for e in entries:
            when = e.occurred_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
            doc.heading(f"{when} - {e.title}", level=3)
            meta = [e.category]
            if e.target_label:
                target = e.target_label + (f":{e.port_label}" if e.port_label else "")
                meta.append(f"{tx['journal_target']}: {target}")
            if e.tool:
                meta.append(f"{tx['journal_tool']}: {e.tool}")
            doc.paragraph(" | ".join(meta), size=8, color=MUTED, gap=2)
            if e.description.strip():
                doc.paragraph(e.description)
            if e.command:
                doc.paragraph(f"{tx['journal_command']}: {e.command}", size=8, font="F3")
            if e.findings.strip():
                doc.paragraph(f"{tx['journal_findings']}: {e.findings}")

    return doc.finish()
