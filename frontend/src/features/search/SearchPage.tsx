import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";

import { RequireProject } from "../../components/RequireProject";
import { EnumBadge } from "../../components/ui/Badge";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import type { SearchHit, SearchResult } from "../../lib/types";

export function hitPath(hit: SearchHit): string {
  switch (hit.link_kind) {
    case "host":
      return `/hosts/${hit.link_id}`;
    case "vulnerability":
      return `/vulnerabilities/${hit.link_id}`;
    case "finding":
      return `/findings/${hit.link_id}`;
    case "target":
      return `/hosts?tab=scope&q=${encodeURIComponent(hit.title.slice(0, 200))}`;
    default:
      return "/projects";
  }
}

export function Results({ projectId, q }: { projectId: string; q: string }) {
  const { t } = useTranslation("search");
  const enabled = q.length >= 2;
  const query = useQuery({
    queryKey: ["search", projectId, q],
    queryFn: () => api<SearchResult>(`/projects/${projectId}/search${qs({ q })}`),
    enabled,
  });
  if (!enabled) return <p className="text-sm text-muted">{t("hint")}</p>;
  if (query.isPending) return <Loading />;
  if (query.isError) return <QueryError error={query.error} onRetry={() => void query.refetch()} />;
  if (query.data.groups.length === 0) return <p className="text-sm text-muted">{t("noResults", { q })}</p>;

  return (
    <div className="space-y-6">
      {query.data.groups.map((g) => (
        <section key={g.kind} aria-label={t(`groups.${g.kind}`)}>
          <h2 className="mb-2 flex items-baseline gap-2 font-semibold">
            {t(`groups.${g.kind}`)}
            <span className="text-xs font-normal text-muted">
              {g.total > g.items.length ? t("moreResults", { count: g.total }) : g.total}
            </span>
          </h2>
          <ul className="space-y-1">
            {g.items.map((h) => (
              <li key={h.id} className="flex items-center gap-2 rounded border border-border bg-surface px-3 py-2 text-sm">
                {h.severity && <EnumBadge kind="severity" value={h.severity} />}
                <Link to={hitPath(h)} className="min-w-0 truncate text-accent underline">
                  {h.title}
                </Link>
                {h.detail && <span className="truncate font-mono text-xs text-muted">{h.detail}</span>}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export function SearchPage() {
  const { t } = useTranslation("search");
  const [params] = useSearchParams();
  const q = (params.get("q") ?? "").trim();
  return (
    <section>
      <PageHeader title={q ? `${t("title")}: ${q}` : t("title")} />
      <RequireProject>{(p) => <Results projectId={p.id} q={q} />}</RequireProject>
    </section>
  );
}
