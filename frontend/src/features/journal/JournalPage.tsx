import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useProjectHosts } from "../../components/HostPortSelect";
import { RequireProject } from "../../components/RequireProject";
import { Button } from "../../components/ui/Button";
import { Pagination } from "../../components/ui/DataTable";
import { Input, Select } from "../../components/ui/Field";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { dayBoundary } from "../../lib/datetime";
import { formatDate } from "../../lib/format";
import { useDebounced, useInitialParam } from "../../lib/hooks";
import { canEditProject } from "../../lib/permissions";
import { JOURNAL_CATEGORIES } from "../../lib/types";
import type { JournalCategories, JournalEntry, Page } from "../../lib/types";
import { JournalEntryCard } from "./JournalEntryCard";
import type { JournalFilterChange } from "./JournalEntryCard";
import { JournalForm } from "./JournalForm";

const LIMIT = 25;

/** Entries grouped under their calendar day, keeping the order they arrive in. */
function byDay(entries: JournalEntry[]): [string, JournalEntry[]][] {
  const groups: [string, JournalEntry[]][] = [];
  for (const e of entries) {
    const day = formatDate(e.occurred_at);
    const last = groups[groups.length - 1];
    if (last && last[0] === day) last[1].push(e);
    else groups.push([day, [e]]);
  }
  return groups;
}

function Timeline({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const { t } = useTranslation(["journal", "common"]);
  const [q, setQ] = useState(useInitialParam("q"));
  const [category, setCategory] = useState(useInitialParam("category"));
  const [tool, setTool] = useState(useInitialParam("tool"));
  const [tag, setTag] = useState(useInitialParam("tag"));
  const [hostId, setHostId] = useState(useInitialParam("host_id"));
  const [portId, setPortId] = useState(useInitialParam("port_id"));
  const [vulnerabilityId, setVulnerabilityId] = useState(useInitialParam("vulnerability_id"));
  const [findingId, setFindingId] = useState(useInitialParam("finding_id"));
  const [credentialId, setCredentialId] = useState(useInitialParam("credential_id"));
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const search = useDebounced(q);
  const toolFilter = useDebounced(tool);
  const hosts = useProjectHosts(projectId);
  const categories = useQuery({
    queryKey: ["journal-categories", projectId],
    queryFn: () => api<JournalCategories>(`/projects/${projectId}/journal/categories`),
  });

  const params = {
    q: search,
    category,
    tool: toolFilter,
    tag,
    host_id: hostId,
    port_id: portId,
    vulnerability_id: vulnerabilityId,
    finding_id: findingId,
    credential_id: credentialId,
    date_from: dayBoundary(from, false),
    date_to: dayBoundary(to, true),
    order,
    limit: LIMIT,
    offset,
  };
  const query = useQuery({
    queryKey: ["journal", projectId, "page", params],
    queryFn: () => api<Page<JournalEntry>>(`/projects/${projectId}/journal${qs(params)}`),
  });

  const reset = () => setOffset(0);
  const filtering = !!(search || category || toolFilter || tag || hostId || portId || vulnerabilityId || findingId || credentialId || from || to);
  const clear = () => {
    setQ("");
    setCategory("");
    setTool("");
    setTag("");
    setHostId("");
    setPortId("");
    setVulnerabilityId("");
    setFindingId("");
    setCredentialId("");
    setFrom("");
    setTo("");
    reset();
  };
  const applyChange = (c: JournalFilterChange) => {
    if (c.host_id !== undefined) setHostId(c.host_id);
    if (c.port_id !== undefined) setPortId(c.port_id);
    if (c.category !== undefined) setCategory(c.category);
    if (c.tag !== undefined) setTag(c.tag);
    if (c.tool !== undefined) setTool(c.tool);
    reset();
  };

  const categoryOptions = [...JOURNAL_CATEGORIES, ...(categories.data?.custom ?? [])];
  const label = (c: string) => ((JOURNAL_CATEGORIES as readonly string[]).includes(c) ? t(`journal:category.${c}`) : c);
  const hostName = hosts.data?.items.find((h) => h.id === hostId)?.name ?? "…";

  const chips: { key: string; text: string; clear: () => void }[] = [];
  if (hostId) chips.push({ key: "host", text: t("journal:filters.host", { name: hostName }), clear: () => setHostId("") });
  if (portId) chips.push({ key: "port", text: t("journal:filters.port", { name: query.data?.items[0]?.port_label ?? "…" }), clear: () => setPortId("") });
  if (vulnerabilityId) chips.push({ key: "vuln", text: t("journal:fields.vulnerability"), clear: () => setVulnerabilityId("") });
  if (findingId) chips.push({ key: "finding", text: t("journal:fields.finding"), clear: () => setFindingId("") });
  if (credentialId) chips.push({ key: "cred", text: t("journal:fields.credential"), clear: () => setCredentialId("") });
  if (tag) chips.push({ key: "tag", text: `#${tag}`, clear: () => setTag("") });

  return (
    <>
      <div className="mb-3 flex flex-wrap items-end gap-2">
        <Input
          aria-label={t("journal:search")}
          placeholder={t("journal:search")}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            reset();
          }}
          className="max-w-sm"
        />
        <Select aria-label={t("journal:fields.category")} value={category} onChange={(e) => { setCategory(e.target.value); reset(); }} className="max-w-[13rem]">
          <option value="">{t("journal:filters.allCategories")}</option>
          {categoryOptions.map((c) => (
            <option key={c} value={c}>{label(c)}</option>
          ))}
        </Select>
        <Select aria-label={t("journal:fields.host")} value={hostId} onChange={(e) => { setHostId(e.target.value); setPortId(""); reset(); }} className="max-w-[12rem]">
          <option value="">{t("journal:filters.allHosts")}</option>
          {(hosts.data?.items ?? []).map((h) => (
            <option key={h.id} value={h.id}>{h.name}</option>
          ))}
        </Select>
        <Input aria-label={t("journal:filters.tool")} placeholder={t("journal:filters.tool")} value={tool} onChange={(e) => { setTool(e.target.value); reset(); }} className="max-w-[9rem]" />
        <Input aria-label={t("journal:filters.tag")} placeholder={t("journal:filters.tag")} value={tag} onChange={(e) => { setTag(e.target.value); reset(); }} className="max-w-[9rem]" />
        <label className="flex flex-col text-xs text-muted">
          {t("journal:filters.from")}
          <Input type="date" value={from} onChange={(e) => { setFrom(e.target.value); reset(); }} />
        </label>
        <label className="flex flex-col text-xs text-muted">
          {t("journal:filters.to")}
          <Input type="date" value={to} onChange={(e) => { setTo(e.target.value); reset(); }} />
        </label>
        <Select aria-label={t("journal:filters.newestFirst")} value={order} onChange={(e) => { setOrder(e.target.value as "asc" | "desc"); reset(); }} className="max-w-[12rem]">
          <option value="desc">{t("journal:filters.newestFirst")}</option>
          <option value="asc">{t("journal:filters.oldestFirst")}</option>
        </Select>
        {filtering && <Button onClick={clear}>{t("journal:filters.clear")}</Button>}
        {canEdit && (
          <Button variant="primary" className="ml-auto" onClick={() => setCreating(true)}>
            {t("journal:new")}
          </Button>
        )}
      </div>
      {chips.length > 0 && (
        <p className="mb-3 flex flex-wrap items-center gap-1.5 text-xs text-muted">
          {t("journal:filters.active")}
          {chips.map((c) => (
            <button key={c.key} type="button" onClick={() => { c.clear(); reset(); }} className="rounded border border-border px-1.5 py-0.5 hover:border-accent" aria-label={`${c.text} ✕`}>
              {c.text} ✕
            </button>
          ))}
        </p>
      )}
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.items.length === 0 ? (
        <div className="rounded border border-dashed border-border p-8 text-center text-sm text-muted">
          {filtering ? t("journal:emptyFiltered") : t("journal:empty")}
        </div>
      ) : (
        <>
          {byDay(query.data.items).map(([day, entries]) => (
            <section key={day} className="mb-4" aria-label={day}>
              <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">{day}</h2>
              <ul className="space-y-2">
                {entries.map((e) => (
                  <JournalEntryCard key={e.id} projectId={projectId} entry={e} canEdit={canEdit} onFilter={applyChange} />
                ))}
              </ul>
            </section>
          ))}
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
      {creating && (
        <JournalForm
          projectId={projectId}
          defaults={{ host_id: hostId, port_id: portId, vulnerability_id: vulnerabilityId, finding_id: findingId, credential_id: credentialId }}
          onClose={() => setCreating(false)}
        />
      )}
    </>
  );
}

export function JournalPage() {
  const { t } = useTranslation("journal");
  return (
    <section>
      <PageHeader title={t("title")} />
      <RequireProject>{(p) => <Timeline projectId={p.id} canEdit={canEditProject(p)} />}</RequireProject>
    </section>
  );
}
