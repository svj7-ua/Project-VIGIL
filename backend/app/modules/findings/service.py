"""Findings: the reportable issues of an assessment.

A finding groups what was found (title, impact, steps, remediation), the assets it affects
(hosts or host+port pairs) and the technical vulnerabilities behind it.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.modules.activity import service as activity
from app.modules.evidence import service as evidence_service
from app.modules.findings import repository as repo
from app.modules.findings.models import Finding, FindingAsset
from app.modules.findings.schemas import (
    AssetOut,
    AssetRef,
    FindingCreate,
    FindingOut,
    FindingUpdate,
    VulnerabilityRef,
)
from app.modules.projects.service import ProjectContext
from app.modules.vulnerabilities.service import resolve_asset
from app.shared.enums import FindingStatus, Severity
from app.shared.pagination import Page, PageParams

_TRACKED = (
    "title",
    "severity",
    "status",
    "description",
    "technical_details",
    "impact",
    "reproduction_steps",
    "remediation",
)


def _flat(f: Finding) -> dict[str, Any]:
    return {k: getattr(f, k) for k in _TRACKED}


def get_finding(db: Session, ctx: ProjectContext, finding_id: uuid.UUID) -> Finding:
    finding = repo.get(db, ctx.project.id, finding_id)
    if finding is None:
        raise NotFoundError("finding.not_found")
    return finding


def to_out(db: Session, findings: list[Finding]) -> list[FindingOut]:
    ids = [f.id for f in findings]
    assets = repo.assets_for(db, ids)
    vulns = repo.vulnerabilities_for(db, ids)
    counts = repo.evidence_counts(db, ids)
    out = []
    for f in findings:
        data = FindingOut.model_validate(f)
        data.assets = [
            AssetOut(
                id=a.id,
                host_id=h.id,
                host_name=h.name,
                host_ip_address=h.ip_address,
                port_id=p.id if p else None,
                port_number=p.number if p else None,
                port_protocol=p.protocol if p else None,
            )
            for a, h, p in assets.get(f.id, [])
        ]
        data.vulnerabilities = [VulnerabilityRef.model_validate(v) for v in vulns.get(f.id, [])]
        data.evidence_count = counts.get(f.id, 0)
        out.append(data)
    return out


def _unique_assets(assets: list[AssetRef]) -> list[AssetRef]:
    return list({(a.host_id, a.port_id): a for a in assets}.values())


def _check_vulnerabilities(
    db: Session, ctx: ProjectContext, ids: list[uuid.UUID]
) -> set[uuid.UUID]:
    wanted = set(ids)
    found = repo.project_vulnerability_ids(db, ctx.project.id, wanted)
    if found != wanted:
        raise NotFoundError("vulnerability.not_found")
    return wanted


def _sync_assets(
    db: Session, ctx: ProjectContext, finding: Finding, assets: list[AssetRef]
) -> None:
    wanted = _unique_assets(assets)
    for asset in wanted:  # every host/port must exist in this project (and match each other)
        resolve_asset(db, ctx, asset.host_id, asset.port_id)
    keep = {(a.host_id, a.port_id) for a in wanted}
    existing = {(r.host_id, r.port_id): r for r in repo.existing_asset_rows(db, finding.id)}
    for key, row in existing.items():
        if key not in keep:
            db.delete(row)
    db.flush()
    for host_id, port_id in keep - existing.keys():
        db.add(FindingAsset(finding_id=finding.id, host_id=host_id, port_id=port_id))
    db.flush()


def _sync_vulnerabilities(
    db: Session, ctx: ProjectContext, finding: Finding, ids: list[uuid.UUID]
) -> None:
    wanted = _check_vulnerabilities(db, ctx, ids)
    current = repo.linked_vulnerability_ids(db, finding.id)
    repo.unlink_vulnerabilities(db, finding.id, current - wanted)
    repo.link_vulnerabilities(db, finding.id, wanted - current)


def list_findings(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None,
    severity: Severity | None,
    status: FindingStatus | None,
    host_id: uuid.UUID | None,
    vulnerability_id: uuid.UUID | None,
    sort: repo.Sort,
) -> Page[FindingOut]:
    rows, total = repo.search(
        db,
        ctx.project.id,
        page,
        q=q,
        severity=severity,
        status=status,
        host_id=host_id,
        vulnerability_id=vulnerability_id,
        sort=sort,
    )
    return Page[FindingOut](
        items=to_out(db, rows), total=total, limit=page.limit, offset=page.offset
    )


def detail(db: Session, ctx: ProjectContext, finding_id: uuid.UUID) -> FindingOut:
    return to_out(db, [get_finding(db, ctx, finding_id)])[0]


def create_finding(db: Session, ctx: ProjectContext, data: FindingCreate) -> FindingOut:
    values = data.model_dump(exclude={"assets", "vulnerability_ids", "references"})
    finding = Finding(
        **values,
        references=list(dict.fromkeys(data.references)),
        project_id=ctx.project.id,
        created_by=ctx.user.id,
    )
    db.add(finding)
    db.flush()
    _sync_assets(db, ctx, finding, data.assets)
    _sync_vulnerabilities(db, ctx, finding, data.vulnerability_ids)
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="finding",
        entity_id=finding.id,
        action="created",
        summary=finding.title,
        changes={"severity": [None, finding.severity.value]},
    )
    return to_out(db, [finding])[0]


def update_finding(
    db: Session, ctx: ProjectContext, finding_id: uuid.UUID, data: FindingUpdate
) -> FindingOut:
    finding = get_finding(db, ctx, finding_id)
    fields = data.model_dump(exclude_unset=True)
    fields.pop("assets", None)  # applied below from the validated model
    fields.pop("vulnerability_ids", None)
    for key in list(fields):
        if fields[key] is None:  # every finding column is NOT NULL
            del fields[key]
    if "references" in fields:
        fields["references"] = list(dict.fromkeys(fields["references"]))

    old = _flat(finding)
    old_assets = len(repo.existing_asset_rows(db, finding.id))
    old_vulns = len(repo.linked_vulnerability_ids(db, finding.id))
    for key, value in fields.items():
        setattr(finding, key, value)
    if data.assets is not None:
        _sync_assets(db, ctx, finding, data.assets)
    if data.vulnerability_ids is not None:
        _sync_vulnerabilities(db, ctx, finding, data.vulnerability_ids)
    db.flush()

    changes = activity.diff(old, _flat(finding))
    new_assets = len(repo.existing_asset_rows(db, finding.id))
    new_vulns = len(repo.linked_vulnerability_ids(db, finding.id))
    if new_assets != old_assets:
        changes["assets"] = [old_assets, new_assets]
    if new_vulns != old_vulns:
        changes["vulnerabilities"] = [old_vulns, new_vulns]
    if changes:
        activity.record(
            db,
            project_id=ctx.project.id,
            user_id=ctx.user.id,
            entity_type="finding",
            entity_id=finding.id,
            action="updated",
            summary=finding.title,
            changes=changes,
        )
    return to_out(db, [finding])[0]


def delete_finding(
    db: Session, ctx: ProjectContext, settings: Settings, finding_id: uuid.UUID
) -> None:
    finding = get_finding(db, ctx, finding_id)
    evidence_service.purge_for_parent(db, ctx, settings, ("finding", finding.id))
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="finding",
        entity_id=finding.id,
        action="deleted",
        summary=finding.title,
    )
    db.delete(finding)  # assets, links, evidence and notes cascade
