import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { HelpButton } from "../../components/help/HelpButton";
import { NotesPanel } from "../../components/NotesPanel";
import { RequireProject } from "../../components/RequireProject";
import { Badge, EnumBadge } from "../../components/ui/Badge";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { formatDateTime } from "../../lib/format";
import { canEditProject } from "../../lib/permissions";
import type { Host, Page, Port, Project, Vulnerability } from "../../lib/types";
import { SavedCommandsPanel } from "../commands/SavedCommandsPanel";
import { CredentialsPanel } from "../credentials/CredentialsPanel";
import { JournalPanel } from "../journal/JournalPanel";

function Info({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-xs text-muted">{label}</div>
      <div>{children || <span className="text-muted">—</span>}</div>
    </div>
  );
}

function PortDetail({ project, portId }: { project: Project; portId: string }) {
  const { t } = useTranslation(["ports", "hosts", "common", "vulnerabilities", "help"]);
  const canEdit = canEditProject(project);
  const port = useQuery({
    queryKey: ["port", project.id, portId],
    queryFn: () => api<Port>(`/projects/${project.id}/ports/${portId}`),
  });
  const hostId = port.data?.host_id;
  const host = useQuery({
    queryKey: ["host", project.id, hostId],
    queryFn: () => api<Host>(`/projects/${project.id}/hosts/${hostId}`),
    enabled: !!hostId,
  });
  const vulns = useQuery({
    queryKey: ["vulnerabilities", project.id, "port", portId],
    queryFn: () => api<Page<Vulnerability>>(`/projects/${project.id}/vulnerabilities${qs({ host_id: hostId, limit: 100 })}`),
    enabled: !!hostId,
  });

  if (port.isPending) return <Loading />;
  if (port.isError) {
    return (
      <div className="space-y-3">
        <QueryError error={port.error} />
        <Link to="/ports" className="text-accent underline">
          {t("ports:detail.back")}
        </Link>
      </div>
    );
  }
  const p = port.data;
  const s = p.service;
  const h = host.data;
  const address = h?.ip_address ?? h?.hostname ?? h?.name ?? "";
  const label = `${p.number}/${p.protocol}`;
  const info = { service: s?.name, port: p.number, product: s?.product, os: h?.os_name };
  const related = (vulns.data?.items ?? []).filter((v) => v.port_id === p.id);

  return (
    <>
      <Link to={h ? `/hosts/${h.id}` : "/ports"} className="mb-2 inline-block text-xs text-accent underline">
        ← {h ? h.name : t("ports:detail.back")}
      </Link>
      <PageHeader
        title={`${address ? `${address}:` : ""}${label}${s?.name ? ` — ${s.name}` : ""}`}
        actions={<HelpButton subject={s?.name ?? label} target={{ kind: "context", subject: s?.name ?? label, info }} />}
      />

      <section aria-label={t("ports:detail.info")} className="mb-6 grid gap-3 rounded-lg border border-border bg-surface p-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
        <Info label={t("ports:fields.state")}>
          <EnumBadge kind="portState" value={p.state} />
        </Info>
        <Info label={t("ports:fields.service")}>{[s?.name, s?.product, s?.version].filter(Boolean).join(" ")}</Info>
        <Info label={t("ports:fields.lastSeen")}>{formatDateTime(p.last_seen_at)}</Info>
        <Info label={t("ports:detail.flags")}>
          {s && (s.is_outdated || s.is_misconfigured) ? (
            <span className="flex gap-1">
              {s.is_outdated && <Badge tone="warn">{t("ports:flags.outdated")}</Badge>}
              {s.is_misconfigured && <Badge tone="bad">{t("ports:flags.misconfigured")}</Badge>}
            </span>
          ) : null}
        </Info>
        {s && s.cves.length > 0 && (
          <div className="sm:col-span-2 lg:col-span-4">
            <div className="text-xs text-muted">CVE</div>
            <div className="flex flex-wrap gap-1">
              {s.cves.map((cve) => (
                <a key={cve} href={`https://nvd.nist.gov/vuln/detail/${encodeURIComponent(cve)}`} target="_blank" rel="noreferrer noopener" title={t("ports:service.openCve", { cve })}>
                  <Badge tone="crit">{cve}</Badge>
                </a>
              ))}
            </div>
          </div>
        )}
        {s?.banner && (
          <div className="sm:col-span-2 lg:col-span-4">
            <div className="text-xs text-muted">Banner</div>
            <pre className="overflow-x-auto rounded border border-border bg-bg p-2 font-mono text-xs">{s.banner}</pre>
          </div>
        )}
      </section>

      <div className="space-y-8">
        <section>
          <h2 className="mb-1 font-semibold">{t("vulnerabilities:title")}</h2>
          {related.length > 0 ? (
            <ul className="space-y-1 text-sm">
              {related.map((v) => (
                <li key={v.id} className="flex items-center gap-2">
                  <EnumBadge kind="severity" value={v.severity} />
                  <Link className="text-accent underline" to={`/vulnerabilities/${v.id}`}>
                    {v.title}
                  </Link>
                  <EnumBadge kind="vulnerabilityStatus" value={v.status} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">{t("ports:detail.noVulnerabilities")}</p>
          )}
        </section>
        <JournalPanel projectId={project.id} filter={{ port_id: p.id }} defaults={{ host_id: p.host_id, port_id: p.id, tool: "" }} canWrite={canEdit} />
        <SavedCommandsPanel projectId={project.id} info={info} canEdit={canEdit} values={{ TARGET: address, PORT: String(p.number) }} />
        <CredentialsPanel projectId={project.id} filter={{ port_id: p.id }} defaults={{ host_id: p.host_id, port_id: p.id }} canWrite={canEdit} />
        <NotesPanel projectId={project.id} target={{ port_id: p.id }} canWrite={canEdit} />
      </div>
    </>
  );
}

export function PortDetailPage() {
  const { portId } = useParams();
  return <RequireProject>{(project) => <PortDetail project={project} portId={portId ?? ""} />}</RequireProject>;
}
