import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { BarList } from "../../components/charts/BarList";
import type { BarItem, BarTone } from "../../components/charts/BarList";
import { RequireProject } from "../../components/RequireProject";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api } from "../../lib/api";
import { formatDateTime } from "../../lib/format";
import type { Dashboard } from "../../lib/types";
import { ActivityEntry } from "../activity/ActivityEntry";
import { ExportPanel } from "./ExportPanel";

const SEVERITY_TONE: Record<string, BarTone> = {
  critical: "critical",
  high: "high",
  medium: "medium",
  low: "low",
  info: "info",
};
const FINDING_TONE: Record<string, BarTone> = {
  draft: "info",
  open: "critical",
  confirmed: "high",
  accepted_risk: "medium",
  remediated: "accent",
  false_positive: "info",
};

const CARDS = [
  ["targets", "/hosts"],
  ["hosts", "/hosts"],
  ["hosts_up", "/hosts?status=up"],
  ["open_ports", "/ports?state=open"],
  ["services", "/ports"],
  ["vulnerabilities", "/vulnerabilities?active=true"],
  ["findings", "/findings"],
  ["evidence", "/findings"],
] as const;
const CARD_LABEL: Record<(typeof CARDS)[number][0], string> = {
  targets: "targets",
  hosts: "hosts",
  hosts_up: "hostsUp",
  open_ports: "openPorts",
  services: "services",
  vulnerabilities: "vulnerabilities",
  findings: "findings",
  evidence: "evidence",
};

function Card({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section aria-label={title} className="rounded-lg border border-border bg-surface p-4">
      <h2 className="mb-3 text-sm font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function Overview({ projectId }: { projectId: string }) {
  const { t } = useTranslation(["dashboard", "enums", "common"]);
  const query = useQuery({
    queryKey: ["dashboard", projectId],
    queryFn: () => api<Dashboard>(`/projects/${projectId}/dashboard`),
  });
  if (query.isPending) return <Loading />;
  if (query.isError) return <QueryError error={query.error} onRetry={() => void query.refetch()} />;
  const d = query.data;
  const empty = d.counts.hosts === 0 && d.counts.targets === 0 && d.counts.findings === 0;

  const severity: BarItem[] = d.vulnerabilities_by_severity.map((s) => ({
    key: s.key,
    label: t(`enums:severity.${s.key}`),
    value: s.count,
    tone: SEVERITY_TONE[s.key],
    to: `/vulnerabilities?severity=${s.key}&active=true`,
  }));
  const findings: BarItem[] = d.findings_by_status.map((s) => ({
    key: s.key,
    label: t(`enums:findingStatus.${s.key}`),
    value: s.count,
    tone: FINDING_TONE[s.key],
    to: `/findings?status=${s.key}`,
  }));
  const services: BarItem[] = d.top_services.map((s) => ({
    key: s.key,
    label: s.key,
    value: s.count,
    to: `/ports?q=${encodeURIComponent(s.key)}`,
  }));

  return (
    <div className="space-y-6">
      {empty && (
        <div className="rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted">
          <p className="mb-3">{t("dashboard:empty")}</p>
          <Link to="/hosts" className="text-accent underline">
            {t("dashboard:addTarget")} / {t("dashboard:addHost")}
          </Link>
        </div>
      )}
      <ul className="grid grid-cols-2 gap-3 md:grid-cols-4" aria-label={t("dashboard:title")}>
        {CARDS.map(([key, to]) => (
          <li key={key}>
            <Link to={to} className="block rounded-lg border border-border bg-surface p-3 hover:border-accent">
              <div className="text-2xl font-semibold tabular-nums">{d.counts[key]}</div>
              <div className="text-xs text-muted">{t(`dashboard:cards.${CARD_LABEL[key]}`)}</div>
            </Link>
          </li>
        ))}
      </ul>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title={t("dashboard:charts.severity")}>
          <BarList items={severity} ariaLabel={t("dashboard:charts.severity")} emptyText={t("dashboard:charts.noData")} />
        </Card>
        <Card title={t("dashboard:charts.findings")}>
          <BarList items={findings} ariaLabel={t("dashboard:charts.findings")} emptyText={t("dashboard:charts.noData")} />
        </Card>
        <Card title={t("dashboard:charts.services")}>
          <BarList items={services} ariaLabel={t("dashboard:charts.services")} emptyText={t("dashboard:charts.noData")} />
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={t("dashboard:recentAssets")}>
          {d.recent_assets.length === 0 ? (
            <p className="text-sm text-muted">{t("dashboard:noAssets")}</p>
          ) : (
            <ul className="space-y-1.5 text-sm">
              {d.recent_assets.map((a) => (
                <li key={`${a.kind}-${a.id}`} className="flex items-center justify-between gap-2">
                  <span className="min-w-0 truncate">
                    <span className="mr-2 text-xs text-muted">{t(`dashboard:kind.${a.kind}`)}</span>
                    <Link className="font-mono text-xs text-accent underline" to={`/hosts/${a.host_id}`}>
                      {a.label}
                    </Link>
                    {a.detail && <span className="ml-2 text-xs text-muted">{a.detail}</span>}
                  </span>
                  <time className="shrink-0 text-xs text-muted" dateTime={a.first_seen_at}>
                    {formatDateTime(a.first_seen_at)}
                  </time>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title={t("dashboard:recentActivity")}>
          {d.recent_activity.length === 0 ? (
            <p className="text-sm text-muted">{t("dashboard:noActivity")}</p>
          ) : (
            <>
              <ol className="space-y-2">
                {d.recent_activity.map((e) => (
                  <ActivityEntry key={e.id} event={e} compact />
                ))}
              </ol>
              <Link to="/activity" className="mt-2 inline-block text-xs text-accent underline">
                {t("dashboard:viewAll")}
              </Link>
            </>
          )}
        </Card>
      </div>

      <ExportPanel projectId={projectId} />
    </div>
  );
}

export function DashboardPage() {
  const { t } = useTranslation("dashboard");
  return (
    <section>
      <PageHeader title={t("title")} />
      <p className="-mt-2 mb-4 text-sm text-muted">{t("subtitle")}</p>
      <RequireProject>{(p) => <Overview projectId={p.id} />}</RequireProject>
    </section>
  );
}

