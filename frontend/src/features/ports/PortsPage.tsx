import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { RequireProject } from "../../components/RequireProject";
import { Checkbox, Input, Select } from "../../components/ui/Field";
import { Pagination } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { useDebounced, useInitialParam } from "../../lib/hooks";
import { PORT_PROTOCOLS, PORT_STATES } from "../../lib/types";
import type { Page, PortProtocol, PortState, ProjectPort } from "../../lib/types";
import { DataTable, portColumns } from "./PortsTable";

const LIMIT = 25;

function ProjectPorts({ projectId }: { projectId: string }) {
  const { t } = useTranslation(["ports", "common", "enums"]);
  const navigate = useNavigate();
  const [q, setQ] = useState(useInitialParam("q"));
  const [state, setState] = useState<PortState | "">(useInitialParam("state", PORT_STATES));
  const [protocol, setProtocol] = useState<PortProtocol | "">("");
  const [outdated, setOutdated] = useState(false);
  const [misconfigured, setMisconfigured] = useState(false);
  const [offset, setOffset] = useState(0);
  const search = useDebounced(q);

  const query = useQuery({
    queryKey: ["ports", projectId, search, state, protocol, outdated, misconfigured, offset],
    queryFn: () =>
      api<Page<ProjectPort>>(
        `/projects/${projectId}/ports${qs({
          q: search,
          state,
          protocol,
          outdated: outdated || undefined,
          misconfigured: misconfigured || undefined,
          limit: LIMIT,
          offset,
        })}`,
      ),
  });

  const reset = () => setOffset(0);
  const columns: Column<ProjectPort>[] = [
    {
      key: "host",
      header: t("ports:fields.host"),
      cell: (p) => (
        <div>
          <span className="font-medium">{p.host_name}</span>
          <div className="font-mono text-xs text-muted">{p.host_ip_address ?? p.host_hostname}</div>
        </div>
      ),
    },
    ...(portColumns(t as unknown as (key: string) => string) as Column<ProjectPort>[]),
  ];

  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input
          aria-label={t("ports:search")}
          placeholder={t("ports:search")}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            reset();
          }}
          className="max-w-xs"
        />
        <Select
          aria-label={t("ports:fields.state")}
          value={state}
          onChange={(e) => {
            setState(e.target.value as PortState | "");
            reset();
          }}
          className="max-w-[11rem]"
        >
          <option value="">{t("ports:filters.allStates")}</option>
          {PORT_STATES.map((s) => (
            <option key={s} value={s}>
              {t(`enums:portState.${s}`)}
            </option>
          ))}
        </Select>
        <Select
          aria-label={t("ports:fields.protocol")}
          value={protocol}
          onChange={(e) => {
            setProtocol(e.target.value as PortProtocol | "");
            reset();
          }}
          className="max-w-[11rem]"
        >
          <option value="">{t("ports:filters.allProtocols")}</option>
          {PORT_PROTOCOLS.map((p) => (
            <option key={p} value={p}>
              {t(`enums:protocol.${p}`)}
            </option>
          ))}
        </Select>
        <Checkbox
          id="f-outdated"
          label={t("ports:filters.outdated")}
          checked={outdated}
          onChange={(e) => {
            setOutdated(e.target.checked);
            reset();
          }}
        />
        <Checkbox
          id="f-misconf"
          label={t("ports:filters.misconfigured")}
          checked={misconfigured}
          onChange={(e) => {
            setMisconfigured(e.target.checked);
            reset();
          }}
        />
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
            rowKey={(p) => p.id}
            onRowClick={(p) => navigate(`/hosts/${p.host_id}`)}
            caption={t("ports:title")}
            empty={t("ports:empty")}
          />
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
    </>
  );
}

export function PortsPage() {
  const { t } = useTranslation("ports");
  return (
    <section>
      <PageHeader title={t("title")} />
      <RequireProject>{(project) => <ProjectPorts projectId={project.id} />}</RequireProject>
    </section>
  );
}
