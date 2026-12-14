import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Badge, EnumBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { DataTable, Pagination } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { Input, Select } from "../../components/ui/Field";
import { Loading, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { formatDateTime } from "../../lib/format";
import { useDebounced, useInitialParam } from "../../lib/hooks";
import { HOST_STATUSES } from "../../lib/types";
import type { Host, HostStatus, Page, Tag } from "../../lib/types";
import { HostForm } from "./HostForm";
import { NmapImportDialog } from "./NmapImportDialog";

const LIMIT = 25;

export function HostsPanel({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const { t } = useTranslation(["hosts", "common", "enums", "ports"]);
  const navigate = useNavigate();
  const [q, setQ] = useState(useInitialParam("q"));
  const [status, setStatus] = useState<HostStatus | "">(useInitialParam("status", HOST_STATUSES));
  const [tag, setTag] = useState("");
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const [importing, setImporting] = useState(false);
  const search = useDebounced(q);

  const query = useQuery({
    queryKey: ["hosts", projectId, search, status, tag, offset],
    queryFn: () =>
      api<Page<Host>>(`/projects/${projectId}/hosts${qs({ q: search, status, tag, limit: LIMIT, offset })}`),
  });
  const tags = useQuery({
    queryKey: ["tags", projectId],
    queryFn: () => api<Tag[]>(`/projects/${projectId}/tags`),
  });

  const columns: Column<Host>[] = [
    {
      key: "name",
      header: t("hosts:hosts.fields.name"),
      cell: (h) => (
        <div>
          <span className="font-medium">{h.name}</span>
          <div className="font-mono text-xs text-muted">{[h.ip_address, h.hostname].filter(Boolean).join(" · ")}</div>
        </div>
      ),
    },
    {
      key: "os",
      header: t("hosts:hosts.fields.os"),
      cell: (h) => <span className="text-muted">{[h.os_name, h.os_version].filter(Boolean).join(" ") || "—"}</span>,
    },
    { key: "status", header: t("hosts:hosts.fields.status"), cell: (h) => <EnumBadge kind="hostStatus" value={h.status} /> },
    {
      key: "tags",
      header: t("hosts:hosts.fields.tags"),
      cell: (h) => (
        <div className="flex flex-wrap gap-1">
          {h.tags.map((x) => (
            <Badge key={x}>{x}</Badge>
          ))}
        </div>
      ),
    },
    {
      key: "ports",
      header: t("hosts:hosts.ports"),
      cell: (h) => <span className="text-muted">{t("hosts:hosts.open", { open: h.ports_open, total: h.ports_total })}</span>,
    },
    {
      key: "seen",
      header: t("hosts:hosts.fields.lastSeen"),
      cell: (h) => <span className="text-xs text-muted">{formatDateTime(h.last_seen_at)}</span>,
    },
  ];

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input
          aria-label={t("hosts:hosts.search")}
          placeholder={t("hosts:hosts.search")}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOffset(0);
          }}
          className="max-w-xs"
        />
        <Select
          aria-label={t("hosts:hosts.fields.status")}
          value={status}
          onChange={(e) => {
            setStatus(e.target.value as HostStatus | "");
            setOffset(0);
          }}
          className="max-w-[10rem]"
        >
          <option value="">{t("common:labels.all")}</option>
          {HOST_STATUSES.map((s) => (
            <option key={s} value={s}>
              {t(`enums:hostStatus.${s}`)}
            </option>
          ))}
        </Select>
        <Select
          aria-label={t("hosts:hosts.fields.tags")}
          value={tag}
          onChange={(e) => {
            setTag(e.target.value);
            setOffset(0);
          }}
          className="max-w-[12rem]"
        >
          <option value="">{t("hosts:hosts.allTags")}</option>
          {(tags.data ?? []).map((x) => (
            <option key={x.id} value={x.name}>
              {x.name}
            </option>
          ))}
        </Select>
        {canEdit && (
          <div className="ml-auto flex gap-2">
            <Button onClick={() => setImporting(true)}>{t("hosts:nmap.button")}</Button>
            <Button variant="primary" onClick={() => setCreating(true)}>
              {t("hosts:hosts.new")}
            </Button>
          </div>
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
            rowKey={(h) => h.id}
            onRowClick={(h) => navigate(`/hosts/${h.id}`)}
            caption={t("hosts:tabs.hosts")}
            empty={t("hosts:hosts.empty")}
          />
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
      {importing && <NmapImportDialog projectId={projectId} onClose={() => setImporting(false)} />}
      {creating && (
        <HostForm
          projectId={projectId}
          onClose={() => setCreating(false)}
          onSaved={(h) => navigate(`/hosts/${h.id}`)}
        />
      )}
    </div>
  );
}
