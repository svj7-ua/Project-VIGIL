import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Loading, QueryError } from "../../components/ui/States";
import { getTool } from "../../knowledge";
import { suggest } from "../../knowledge/context";
import type { ContextInfo } from "../../knowledge/context";
import { api } from "../../lib/api";
import type { Page, SavedCommand } from "../../lib/types";
import { CommandCard } from "./CommandCard";

interface Props {
  projectId: string;
  info: ContextInfo;
  canEdit: boolean;
  /** Values that pre-fill placeholders, e.g. `{ TARGET: "10.0.0.5", PORT: "445" }`. */
  values: Record<string, string>;
}

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

/**
 * The project's saved commands whose tool matches what the knowledge base suggests for this
 * context (for an SMB service: smbclient, enum4linux-ng, nmap…). Placeholders such as <TARGET>
 * are filled from the asset on screen, so the command is ready to copy.
 */
export function SavedCommandsPanel({ projectId, info, canEdit, values }: Props) {
  const { t } = useTranslation("commands");
  const wanted = new Set(suggest(info).tools.map((id) => getTool(id)).filter((x) => !!x).flatMap((x) => [norm(x.id), norm(x.name), ...(x.aliases ?? []).map(norm)]));
  const query = useQuery({
    queryKey: ["commands", projectId, "all"],
    queryFn: () => api<Page<SavedCommand>>(`/projects/${projectId}/commands?limit=200`),
  });
  const matches = (query.data?.items ?? []).filter((c) => c.tool && wanted.has(norm(c.tool)));

  return (
    <section aria-label={t("commands:panel.title")} className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">{t("commands:panel.title")}</h2>
        <Link to="/commands" className="text-xs text-accent underline">
          {t("commands:panel.open")}
        </Link>
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : matches.length === 0 ? (
        <p className="rounded border border-dashed border-border p-4 text-sm text-muted">{t("commands:panel.empty")}</p>
      ) : (
        <ul className="space-y-2">
          {matches.map((c) => (
            <CommandCard key={c.id} projectId={projectId} command={c} canEdit={canEdit} context={values} />
          ))}
        </ul>
      )}
    </section>
  );
}
