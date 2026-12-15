import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { useProjectHosts } from "../../components/HostPortSelect";
import { RequireProject } from "../../components/RequireProject";
import { EnumBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { DataTable, Pagination } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { Checkbox, Input, Select } from "../../components/ui/Field";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { formatDate } from "../../lib/format";
import { useDebounced, useInitialParam } from "../../lib/hooks";
import { SEVERITIES, VULNERABILITY_STATUSES } from "../../lib/types";
import type { Page, Severity, Vulnerability, VulnerabilityStatus } from "../../lib/types";
import { VulnerabilityForm } from "./VulnerabilityForm";
import { canEditProject } from "../../lib/permissions";

const LIMIT = 25;
const SORTS = ["severity", "newest", "oldest", "title"] as const;

export function vulnerabilityAsset(v: Vulnerability): string {
  return v.port_number ? `${v.host_name}:${v.port_number}/${v.port_protocol}` : v.host_name;
}

function List({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const { t } = useTranslation(["vulnerabilities", "common", "enums"]);
  const navigate = useNavigate();
  const [q, setQ] = useState(useInitialParam("q"));
  const [severity, setSeverity] = useState<Severity | "">(useInitialParam("severity", SEVERITIES));
  const [status, setStatus] = useState<VulnerabilityStatus | "">(useInitialParam("status", VULNERABILITY_STATUSES));
  const [hostId, setHostId] = useState("");
  const [sort, setSort] = useState<(typeof SORTS)[number]>("severity");
  const [active, setActive] = useState(useInitialParam("active") === "true");
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const search = useDebounced(q);
  const hosts = useProjectHosts(projectId);

  const query = useQuery({
    queryKey: ["vulnerabilities", projectId, search, severity, status, hostId, active, sort, offset],
    queryFn: () =>
      api<Page<Vulnerability>>(
        `/projects/${projectId}/vulnerabilities${qs({ q: search, severity, status, host_id: hostId, active: active || undefined, sort, limit: LIMIT, offset })}`,
      ),
  });
  const reset = () => setOffset(0);

  const columns: Column<Vulnerability>[] = [
    { key: "sev", header: t("vulnerabilities:fields.severity"), cell: (v) => <EnumBadge kind="severity" value={v.severity} /> },
    {
      key: "title",
      header: t("vulnerabilities:fields.title"),
      cell: (v) => (
        <div>
          <span className="font-medium">{v.title}</span>
          {v.cve_id && <div className="font-mono text-xs text-muted">{v.cve_id}</div>}
        </div>
      ),
    },
    { key: "asset", header: t("vulnerabilities:fields.host"), cell: (v) => <span className="font-mono text-xs">{vulnerabilityAsset(v)}</span> },
    { key: "status", header: t("vulnerabilities:fields.status"), cell: (v) => <EnumBadge kind="vulnerabilityStatus" value={v.status} /> },
    { key: "cvss", header: t("vulnerabilities:fields.cvss"), cell: (v) => (v.cvss_score ?? "—") },
    { key: "date", header: t("vulnerabilities:fields.discoveredAt"), cell: (v) => <span className="text-xs text-muted">{formatDate(v.discovered_at)}</span> },
  ];

  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input
          aria-label={t("vulnerabilities:search")}
          placeholder={t("vulnerabilities:search")}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            reset();
          }}
          className="max-w-xs"
        />
        <Select aria-label={t("vulnerabilities:fields.severity")} value={severity} onChange={(e) => { setSeverity(e.target.value as Severity | ""); reset(); }} className="max-w-[11rem]">
          <option value="">{t("vulnerabilities:filters.allSeverities")}</option>
          {SEVERITIES.map((s) => (
            <option key={s} value={s}>{t(`enums:severity.${s}`)}</option>
          ))}
        </Select>
        <Select aria-label={t("vulnerabilities:fields.status")} value={status} onChange={(e) => { setStatus(e.target.value as VulnerabilityStatus | ""); reset(); }} className="max-w-[11rem]">
          <option value="">{t("vulnerabilities:filters.allStatuses")}</option>
          {VULNERABILITY_STATUSES.map((s) => (
            <option key={s} value={s}>{t(`enums:vulnerabilityStatus.${s}`)}</option>
          ))}
        </Select>
        <Select aria-label={t("vulnerabilities:fields.host")} value={hostId} onChange={(e) => { setHostId(e.target.value); reset(); }} className="max-w-[11rem]">
          <option value="">{t("vulnerabilities:filters.allHosts")}</option>
          {(hosts.data?.items ?? []).map((h) => (
            <option key={h.id} value={h.id}>{h.name}</option>
          ))}
        </Select>
        <Select aria-label={t("vulnerabilities:filters.sort")} value={sort} onChange={(e) => { setSort(e.target.value as (typeof SORTS)[number]); reset(); }} className="max-w-[11rem]">
          {SORTS.map((s) => (
            <option key={s} value={s}>{t(`vulnerabilities:filters.sortOptions.${s}`)}</option>
          ))}
        </Select>
        <Checkbox
          id="f-active"
          label={t("vulnerabilities:filters.activeOnly")}
          checked={active}
          onChange={(e) => {
            setActive(e.target.checked);
            reset();
          }}
        />
        {canEdit && (
          <Button variant="primary" className="ml-auto" onClick={() => setCreating(true)}>
            {t("vulnerabilities:new")}
          </Button>
        )}
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={query.data.items}
            rowKey={(v) => v.id}
            onRowClick={(v) => navigate(`/vulnerabilities/${v.id}`)}
            caption={t("vulnerabilities:title")}
            empty={hosts.data && hosts.data.total === 0 ? t("vulnerabilities:needHost") : t("vulnerabilities:empty")}
          />
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
      {creating && (
        <VulnerabilityForm
          projectId={projectId}
          onClose={() => setCreating(false)}
          onSaved={(v) => navigate(`/vulnerabilities/${v.id}`)}
        />
      )}
    </>
  );
}

export function VulnerabilitiesPage() {
  const { t } = useTranslation("vulnerabilities");
  return (
    <section>
      <PageHeader title={t("title")} />
      <RequireProject>{(p) => <List projectId={p.id} canEdit={canEditProject(p)} />}</RequireProject>
    </section>
  );
}
