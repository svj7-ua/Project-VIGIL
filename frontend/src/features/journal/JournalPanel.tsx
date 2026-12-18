import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Button } from "../../components/ui/Button";
import { Loading, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import type { JournalEntry, Page } from "../../lib/types";
import { JournalEntryCard } from "./JournalEntryCard";
import { JournalForm } from "./JournalForm";
import type { JournalDefaults } from "./JournalForm";

const LIMIT = 10;

interface Props {
  projectId: string;
  /** Which entries belong here: e.g. `{ host_id }` or `{ port_id }`. */
  filter: Record<string, string>;
  canWrite: boolean;
  /** Links a new entry starts with (usually the same as the filter). */
  defaults?: JournalDefaults;
  /** Tool/category the form starts with. */
  title?: string;
}

/** The history of one asset, embedded in its detail page. */
export function JournalPanel({ projectId, filter, canWrite, defaults, title }: Props) {
  const { t } = useTranslation(["journal"]);
  const [creating, setCreating] = useState(false);
  const query = useQuery({
    queryKey: ["journal", projectId, "panel", JSON.stringify(filter)],
    queryFn: () => api<Page<JournalEntry>>(`/projects/${projectId}/journal${qs({ ...filter, limit: LIMIT })}`),
  });

  return (
    <section aria-label={title ?? t("journal:panel.title")} className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">{title ?? t("journal:panel.title")}</h2>
        <div className="flex items-center gap-2">
          <Link to={`/journal${qs(filter)}`} className="text-xs text-accent underline">
            {t("journal:panel.viewAll")}
          </Link>
          {canWrite && (
            <Button small variant="primary" onClick={() => setCreating(true)}>
              {t("journal:panel.add")}
            </Button>
          )}
        </div>
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.items.length === 0 ? (
        <p className="rounded border border-dashed border-border p-4 text-sm text-muted">{t("journal:panel.empty")}</p>
      ) : (
        <>
          <ul className="space-y-2">
            {query.data.items.map((e) => (
              <JournalEntryCard key={e.id} projectId={projectId} entry={e} canEdit={canWrite} />
            ))}
          </ul>
          {query.data.total > LIMIT && <p className="text-xs text-muted">{t("journal:panel.more", { count: LIMIT })}</p>}
        </>
      )}
      {creating && <JournalForm projectId={projectId} defaults={defaults ?? filter} onClose={() => setCreating(false)} />}
    </section>
  );
}
