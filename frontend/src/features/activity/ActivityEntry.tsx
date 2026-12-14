import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { formatDateTime } from "../../lib/format";
import type { Activity } from "../../lib/types";

const ROUTES: Record<string, string> = {
  host: "/hosts",
  vulnerability: "/vulnerabilities",
  finding: "/findings",
};

const show = (value: unknown): string =>
  value === null || value === undefined || value === ""
    ? "—"
    : typeof value === "object"
      ? JSON.stringify(value)
      : String(value);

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

/** One line of the activity timeline; `compact` hides the field-by-field changes. */
export function ActivityEntry({ event: e, compact = false }: { event: Activity; compact?: boolean }) {
  const { t } = useTranslation("activity");
  const label = (kind: string, key: string) => t(`${kind}.${key}`, { defaultValue: key });
  const route = ROUTES[e.entity_type];
  const linkable = route && e.entity_id && e.action !== "deleted";
  return (
    <li className="rounded border border-border bg-surface p-3 text-sm">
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
                <Link className="text-accent underline" to={`${route}/${e.entity_id}`}>
                  {e.summary}
                </Link>
              ) : (
                <span className="font-medium">{e.summary}</span>
              )}
            </>
          )}
        </span>
        <time className="text-xs text-muted" dateTime={e.occurred_at}>
          {formatDateTime(e.occurred_at)}
        </time>
      </div>
      {!compact && <Changes changes={e.changes} />}
    </li>
  );
}
