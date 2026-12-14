"""Import an Nmap XML into a project.

Two steps over the same file, so the server keeps no temporary state: ``preview`` reads and
reports what would happen (it writes nothing); ``apply`` does it, all in one transaction, for the
addresses the user picked. Imported data never overwrites what was written by hand: a port keeps
its notes, references and flags, a host keeps its name, tags, target and parent. Every imported
port, changed or not, appends a history observation with ``source=import``.
"""

from __future__ import annotations

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.errors import ValidationFailedError
from app.modules.audit import service as audit
from app.modules.hosts import service as hosts_service
from app.modules.hosts.models import Host
from app.modules.hosts.schemas import HostCreate, HostUpdate
from app.modules.imports.parser import ParsedHost, ParsedPort, ParsedScan, parse_nmap_xml
from app.modules.imports.schemas import ApplyOut, PreviewHost, PreviewOut
from app.modules.imports.scope import in_scope
from app.modules.ports import repository as ports_repo
from app.modules.ports import service as ports_service
from app.modules.ports.models import Port, Service
from app.modules.ports.schemas import PortCreate, PortUpdate, ServiceIn
from app.modules.projects.service import ProjectContext
from app.modules.targets.models import Target
from app.shared.enums import HostStatus, ObservationSource, PortProtocol, PortState

Change = Literal["new", "changed", "unchanged"]


def _find_host(db: Session, ctx: ProjectContext, parsed: ParsedHost) -> Host | None:
    """The host for an address: same IP (preferring the same hostname), else a host registered by
    hand with that hostname and no IP yet (it gets the IP when imported)."""
    candidates = list(
        db.scalars(
            select(Host)
            .where(Host.project_id == ctx.project.id, Host.ip_address == parsed.address)
            .order_by(Host.created_at, Host.id)
        )
    )
    for host in candidates:
        if parsed.hostname and host.hostname == parsed.hostname:
            return host
    if candidates:
        return candidates[0]
    if parsed.hostname:
        return db.scalar(
            select(Host)
            .where(
                Host.project_id == ctx.project.id,
                Host.hostname == parsed.hostname,
                Host.ip_address.is_(None),
            )
            .order_by(Host.created_at, Host.id)
            .limit(1)
        )
    return None


def _ports_of(
    db: Session, host: Host | None
) -> dict[tuple[int, PortProtocol], tuple[Port, Service | None]]:
    """All current ports of a host with their services, in two queries."""
    if host is None:
        return {}
    ports = list(db.scalars(select(Port).where(Port.host_id == host.id)))
    services = ports_repo.services_for_ports(db, [p.id for p in ports])
    return {(p.number, p.protocol): (p, services.get(p.id)) for p in ports}


def _merged_service(existing: Service | None, parsed: ParsedPort) -> ServiceIn | None:
    """Nmap's service data layered over what is there; None means "leave the service alone"."""
    if not parsed.service_name:
        return None
    if parsed.guessed and existing is not None:
        return None  # Nmap's guess from the port number must not replace what is already known
    base = existing
    return ServiceIn(
        name=parsed.service_name,
        product=parsed.product or (base.product if base else None),
        version=parsed.version or (base.version if base else None),
        banner=base.banner if base else None,
        extra_info=parsed.extra_info or (base.extra_info if base else ""),
        config_observations=base.config_observations if base else "",
        references=list(base.references) if base else [],
        is_outdated=base.is_outdated if base else False,
        is_misconfigured=base.is_misconfigured if base else False,
    )


def _classify(port: Port | None, service: Service | None, parsed: ParsedPort) -> Change:
    if port is None:
        return "new"
    if parsed.state is not PortState.UNKNOWN and port.state != parsed.state:
        return "changed"
    merged = _merged_service(service, parsed)
    if merged is not None and (
        service is None
        or (service.name, service.product, service.version, service.extra_info)
        != (merged.name, merged.product, merged.version, merged.extra_info)
    ):
        return "changed"
    return "unchanged"


def _scan(data: bytes) -> ParsedScan:
    return parse_nmap_xml(data)


def preview(db: Session, ctx: ProjectContext, data: bytes) -> PreviewOut:
    scan = _scan(data)
    targets = list(db.scalars(select(Target).where(Target.project_id == ctx.project.id)))
    out: list[PreviewHost] = []
    for parsed in scan.hosts:
        host = _find_host(db, ctx, parsed)
        counts = {"new": 0, "changed": 0, "unchanged": 0}
        current = _ports_of(db, host)
        for port in parsed.ports:
            existing, service = current.get((port.number, port.protocol), (None, None))
            counts[_classify(existing, service, port)] += 1
        out.append(
            PreviewHost(
                address=parsed.address,
                hostname=parsed.hostname,
                status=parsed.status,
                os_name=parsed.os_name,
                exists=host is not None,
                host_id=host.id if host else None,
                in_scope=in_scope(
                    parsed.address, parsed.hostname or (host.hostname if host else None), targets
                ),
                ports_total=len(parsed.ports),
                ports_new=counts["new"],
                ports_changed=counts["changed"],
                ports_unchanged=counts["unchanged"],
                ports_skipped=parsed.skipped_ports,
            )
        )
    return PreviewOut(scan_started_at=scan.started_at, hosts=out, skipped_hosts=scan.skipped_hosts)


def apply(
    db: Session,
    ctx: ProjectContext,
    data: bytes,
    addresses: list[str],
    *,
    create_hosts: bool,
) -> ApplyOut:
    scan = _scan(data)
    by_address = {h.address: h for h in scan.hosts}
    chosen = list(dict.fromkeys(a.strip() for a in addresses if a.strip()))
    if not chosen:
        raise ValidationFailedError("import.nothing_selected")
    unknown = [a for a in chosen if a not in by_address]
    if unknown:
        raise ValidationFailedError("import.address_unknown", address=unknown[0])

    totals = dict.fromkeys(
        (
            "hosts_created",
            "hosts_updated",
            "hosts_skipped",
            "ports_created",
            "ports_updated",
            "ports_unchanged",
        ),
        0,
    )
    for address in chosen:
        parsed = by_address[address]
        host = _find_host(db, ctx, parsed)
        skip_existing = False
        host_counted = False
        if host is None:
            if not create_hosts:
                totals["hosts_skipped"] += 1
                continue
            host = hosts_service.create_host(
                db,
                ctx,
                HostCreate(
                    name=(parsed.hostname or parsed.address)[:255],
                    ip_address=parsed.address,
                    hostname=parsed.hostname,
                    os_name=parsed.os_name,
                    status=parsed.status,
                    first_seen_at=parsed.scanned_at or scan.started_at,
                ),
            )
            totals["hosts_created"] += 1
            host_counted = True
        else:
            # A scan older than what we already know must not overwrite the current picture.
            stale = parsed.scanned_at is not None and parsed.scanned_at < host.last_seen_at
            fields: dict[str, object] = {}
            if host.ip_address is None:
                fields["ip_address"] = parsed.address
            if (
                not stale
                and parsed.status is not HostStatus.UNKNOWN
                and parsed.status != host.status
            ):
                fields["status"] = parsed.status
            if parsed.os_name and not host.os_name:
                fields["os_name"] = parsed.os_name
            if fields:
                hosts_service.update_host(db, ctx, host.id, HostUpdate(**fields))
                totals["hosts_updated"] += 1
                host_counted = True
            if not stale:
                host.last_seen_at = utcnow()
            skip_existing = stale

        current = _ports_of(db, host)
        port_changes_before = totals["ports_created"] + totals["ports_updated"]
        for port in parsed.ports:
            existing, service = current.get((port.number, port.protocol), (None, None))
            change = _classify(existing, service, port)
            if existing is not None and skip_existing:
                totals["ports_unchanged"] += 1
                continue
            if existing is None:
                ports_service.create_port(
                    db,
                    ctx,
                    host.id,
                    PortCreate(
                        number=port.number,
                        protocol=port.protocol,
                        state=port.state,
                        service=_merged_service(None, port),
                    ),
                    source=ObservationSource.IMPORT,
                )
                totals["ports_created"] += 1
                continue
            update: dict[str, object] = {}
            if port.state is not PortState.UNKNOWN:  # "unfiltered" says nothing about open/closed
                update["state"] = port.state
            merged = _merged_service(service, port)
            if merged is not None:
                update["service"] = merged
            ports_service.update_port(
                db, ctx, existing.id, PortUpdate(**update), source=ObservationSource.IMPORT
            )
            totals["ports_updated" if change == "changed" else "ports_unchanged"] += 1
        if (
            not host_counted
            and totals["ports_created"] + totals["ports_updated"] > port_changes_before
        ):
            totals["hosts_updated"] += 1  # the host itself did not change, its ports did

    audit.log(db, "import.nmap", user_id=ctx.user.id, project_id=str(ctx.project.id), **totals)
    return ApplyOut(**totals)


__all__ = ["apply", "preview"]
