import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { RequireProject } from "../../components/RequireProject";
import { Button } from "../../components/ui/Button";
import { Pagination } from "../../components/ui/DataTable";
import { Input, Select } from "../../components/ui/Field";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { TOOLS } from "../../knowledge";
import { api, qs } from "../../lib/api";
import { useDebounced, useInitialParam } from "../../lib/hooks";
import { canEditProject } from "../../lib/permissions";
import { JOURNAL_CATEGORIES } from "../../lib/types";
import type { Page, SavedCommand } from "../../lib/types";
import { CommandCard } from "./CommandCard";
import { CommandForm } from "./CommandForm";

const LIMIT = 20;

function Library({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const { t } = useTranslation(["commands", "journal"]);
  const [q, setQ] = useState(useInitialParam("q"));
  const [tool, setTool] = useState(useInitialParam("tool"));
  const [category, setCategory] = useState(useInitialParam("category"));
  const [tag, setTag] = useState(useInitialParam("tag"));
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const search = useDebounced(q);
  const params = { q: search, tool, category, tag, limit: LIMIT, offset };
  const query = useQuery({
    queryKey: ["commands", projectId, params],
    queryFn: () => api<Page<SavedCommand>>(`/projects/${projectId}/commands${qs(params)}`),
  });
  const reset = () => setOffset(0);
  const filtering = !!(search || tool || category || tag);

  return (
    <>
      <p className="mb-3 text-sm text-muted">{t("commands:notExecuted")}</p>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input aria-label={t("commands:search")} placeholder={t("commands:search")} value={q} onChange={(e) => { setQ(e.target.value); reset(); }} className="max-w-sm" />
        <Select aria-label={t("commands:fields.tool")} value={tool} onChange={(e) => { setTool(e.target.value); reset(); }} className="max-w-[12rem]">
          <option value="">{t("commands:filters.allTools")}</option>
          {TOOLS.map((x) => (
            <option key={x.id} value={x.name}>{x.name}</option>
          ))}
        </Select>
        <Select aria-label={t("commands:fields.category")} value={category} onChange={(e) => { setCategory(e.target.value); reset(); }} className="max-w-[14rem]">
          <option value="">{t("commands:filters.allCategories")}</option>
          {JOURNAL_CATEGORIES.map((c) => (
            <option key={c} value={c}>{t(`journal:category.${c}`)}</option>
          ))}
        </Select>
        <Input aria-label={t("commands:filters.tag")} placeholder={t("commands:filters.tag")} value={tag} onChange={(e) => { setTag(e.target.value); reset(); }} className="max-w-[9rem]" />
        {canEdit && (
          <Button variant="primary" className="ml-auto" onClick={() => setCreating(true)}>
            {t("commands:new")}
          </Button>
        )}
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.items.length === 0 ? (
        <div className="rounded border border-dashed border-border p-8 text-center text-sm text-muted">
          {filtering ? t("commands:emptyFiltered") : t("commands:empty")}
        </div>
      ) : (
        <>
          <ul className="space-y-2">
            {query.data.items.map((c) => (
              <CommandCard key={c.id} projectId={projectId} command={c} canEdit={canEdit} />
            ))}
          </ul>
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
      {creating && <CommandForm projectId={projectId} onClose={() => setCreating(false)} />}
    </>
  );
}

export function CommandsPage() {
  const { t } = useTranslation("commands");
  return (
    <section>
      <PageHeader title={t("title")} />
      <RequireProject>{(p) => <Library projectId={p.id} canEdit={canEditProject(p)} />}</RequireProject>
    </section>
  );
}
