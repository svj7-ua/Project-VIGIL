import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { RequireProject } from "../../components/RequireProject";
import { Select } from "../../components/ui/Field";
import { Pagination } from "../../components/ui/DataTable";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { formatDateTime } from "../../lib/format";
import type { Activity, Page } from "../../lib/types";

const LIMIT = 30;
const ENTITIES = ["project", "target", "host", "port", "vulnerability", "finding", "evidence", "note"];
const ACTIONS = ["created", "updated", "deleted"];

const ROUTES: Record<string, string> = {
  host: "/hosts",
  vulnerability: "/vulnerabilities",
  finding: "/findings",
};

const show = (value: unknown): string =>
  value === null || value === undefined || value === "" ? "—" : typeof value === "object" ? JSON.stringify(value) : String(value);

function Changes({ changes }: { changes: Record<string, unknown> }) {
  const { t } = useTranslation("activity");
  const entries = Object.entries(changes);
  if (entries.length === 0) return null;
  return (
    <dl aria-label={t("changes")} className="mt-1 space-y-0.5 text-xs text-muted">
      {entries.map(([key, value]) => {
        const [before, after] = Array.isArray(value) ? value : [undefined, value];
        return (
          <div key={key} className="break-words">
            <dt className="inline font-mono">{key}</dt>
            <dd className="ml-2 inline">
              <span title={t("from")}>{show(before)}</span> → <span title={t("to")}>{show(after)}</span>
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

function Timeline({ projectId }: { projectId: string }) {
  const { t } = useTranslation("activity");
  const [entity, setEntity] = useState("");
  const [action, setAction] = useState("");
  const [offset, setOffset] = useState(0);

  const query = useQuery({
    queryKey: ["activity", projectId, entity, action, offset],
    queryFn: () =>
      api<Page<Activity>>(`/projects/${projectId}/activity${qs({ entity_type: entity, action, limit: LIMIT, offset })}`),
  });

  const label = (kind: string, key: string) => t(`${kind}.${key}`, { defaultValue: key });

  return (
    <>
      <div className="mb-3 flex flex-wrap gap-2">
        <Select aria-label={t("allEntities")} value={entity} onChange={(e) => { setEntity(e.target.value); setOffset(0); }} className="max-w-[12rem]">
          <option value="">{t("allEntities")}</option>
          {ENTITIES.map((x) => (<option key={x} value={x}>{label("entity", x)}</option>))}
        </Select>
        <Select aria-label={t("allActions")} value={action} onChange={(e) => { setAction(e.target.value); setOffset(0); }} className="max-w-[12rem]">
          <option value="">{t("allActions")}</option>
          {ACTIONS.map((x) => (<option key={x} value={x}>{label("action", x)}</option>))}
        </Select>
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.items.length === 0 ? (
        <p className="rounded border border-dashed border-border p-6 text-center text-sm text-muted">{t("empty")}</p>
      ) : (
        <>
          <ol className="space-y-2">
            {query.data.items.map((e) => {
              const route = ROUTES[e.entity_type];
              const linkable = route && e.entity_id && e.action !== "deleted";
              return (
                <li key={e.id} className="rounded border border-border bg-surface p-3 text-sm">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <span>
                      {t("line", {
                        user: e.user_name ?? t("system"),
                        action: label("action", e.action),
                        entity: label("entity", e.entity_type).toLowerCase(),
                      })}
                      {e.summary && (
                        <>
                          {": "}
                          {linkable ? (
                            <Link className="text-accent underline" to={`${route}/${e.entity_id}`}>{e.summary}</Link>
                          ) : (
                            <span className="font-medium">{e.summary}</span>
                          )}
                        </>
                      )}
                    </span>
                    <time className="text-xs text-muted" dateTime={e.occurred_at}>{formatDateTime(e.occurred_at)}</time>
                  </div>
                  <Changes changes={e.changes} />
                </li>
              );
            })}
          </ol>
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
    </>
  );
}

export function ActivityPage() {
  const { t } = useTranslation("activity");
  return (
    <section>
      <PageHeader title={t("title")} />
      <RequireProject>{(p) => <Timeline projectId={p.id} />}</RequireProject>
    </section>
  );
}
