import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { RequireProject } from "../../components/RequireProject";
import { Select } from "../../components/ui/Field";
import { Pagination } from "../../components/ui/DataTable";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import type { Activity, Page } from "../../lib/types";
import { ActivityEntry } from "./ActivityEntry";

const LIMIT = 30;
const ENTITIES = ["project", "target", "host", "port", "vulnerability", "finding", "evidence", "note"];
const ACTIONS = ["created", "updated", "deleted"];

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
            {query.data.items.map((e) => (
              <ActivityEntry key={e.id} event={e} />
            ))}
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
