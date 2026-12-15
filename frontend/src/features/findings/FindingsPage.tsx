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
import { Input, Select } from "../../components/ui/Field";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { formatDate } from "../../lib/format";
import { useDebounced, useInitialParam } from "../../lib/hooks";
import { FINDING_STATUSES, SEVERITIES } from "../../lib/types";
import type { Finding, FindingStatus, Page, Severity } from "../../lib/types";
import { FindingForm } from "./FindingForm";
import { canEditProject } from "../../lib/permissions";

const LIMIT = 25;

function List({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const { t } = useTranslation(["findings", "common", "enums"]);
  const navigate = useNavigate();
  const [q, setQ] = useState(useInitialParam("q"));
  const [severity, setSeverity] = useState<Severity | "">(useInitialParam("severity", SEVERITIES));
  const [status, setStatus] = useState<FindingStatus | "">(useInitialParam("status", FINDING_STATUSES));
  const [hostId, setHostId] = useState("");
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const search = useDebounced(q);
  const hosts = useProjectHosts(projectId);

  const query = useQuery({
    queryKey: ["findings", projectId, search, severity, status, hostId, offset],
    queryFn: () =>
      api<Page<Finding>>(
        `/projects/${projectId}/findings${qs({ q: search, severity, status, host_id: hostId, limit: LIMIT, offset })}`,
      ),
  });
  const reset = () => setOffset(0);

  const columns: Column<Finding>[] = [
    { key: "sev", header: t("findings:fields.severity"), cell: (f) => <EnumBadge kind="severity" value={f.severity} /> },
    { key: "title", header: t("findings:fields.title"), cell: (f) => <span className="font-medium">{f.title}</span> },
    { key: "status", header: t("findings:fields.status"), cell: (f) => <EnumBadge kind="findingStatus" value={f.status} /> },
    {
      key: "counts",
      header: "",
      cell: (f) => (
        <span className="text-xs text-muted">
          {t("findings:counts.assets", { count: f.assets.length })} ·{" "}
          {t("findings:counts.vulns", { count: f.vulnerabilities.length })} ·{" "}
          {t("findings:counts.evidence", { count: f.evidence_count })}
        </span>
      ),
    },
    { key: "date", header: t("common:labels.updated"), cell: (f) => <span className="text-xs text-muted">{formatDate(f.updated_at)}</span> },
  ];

  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input aria-label={t("findings:search")} placeholder={t("findings:search")} value={q} onChange={(e) => { setQ(e.target.value); reset(); }} className="max-w-xs" />
        <Select aria-label={t("findings:fields.severity")} value={severity} onChange={(e) => { setSeverity(e.target.value as Severity | ""); reset(); }} className="max-w-[11rem]">
          <option value="">{t("findings:filters.allSeverities")}</option>
          {SEVERITIES.map((s) => (<option key={s} value={s}>{t(`enums:severity.${s}`)}</option>))}
        </Select>
        <Select aria-label={t("findings:fields.status")} value={status} onChange={(e) => { setStatus(e.target.value as FindingStatus | ""); reset(); }} className="max-w-[11rem]">
          <option value="">{t("findings:filters.allStatuses")}</option>
          {FINDING_STATUSES.map((s) => (<option key={s} value={s}>{t(`enums:findingStatus.${s}`)}</option>))}
        </Select>
        <Select aria-label={t("findings:assets.host")} value={hostId} onChange={(e) => { setHostId(e.target.value); reset(); }} className="max-w-[11rem]">
          <option value="">{t("findings:filters.allHosts")}</option>
          {(hosts.data?.items ?? []).map((h) => (<option key={h.id} value={h.id}>{h.name}</option>))}
        </Select>
        {canEdit && (
          <Button variant="primary" className="ml-auto" onClick={() => setCreating(true)}>
            {t("findings:new")}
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
            rowKey={(f) => f.id}
            onRowClick={(f) => navigate(`/findings/${f.id}`)}
            caption={t("findings:title")}
            empty={t("findings:empty")}
          />
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
      {creating && (
        <FindingForm projectId={projectId} onClose={() => setCreating(false)} onSaved={(f) => navigate(`/findings/${f.id}`)} />
      )}
    </>
  );
}

export function FindingsPage() {
  const { t } = useTranslation("findings");
  return (
    <section>
      <PageHeader title={t("title")} />
      <RequireProject>{(p) => <List projectId={p.id} canEdit={canEditProject(p)} />}</RequireProject>
    </section>
  );
}
