import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { CopyButton } from "../../components/CopyButton";
import { Markdown } from "../../components/Markdown";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/Modal";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { invalidateProjectData } from "../../lib/hooks";
import { JOURNAL_CATEGORIES } from "../../lib/types";
import type { JournalEntry } from "../../lib/types";
import { FlagForm } from "../ctf/FlagForm";
import { useActiveProject } from "../projects/ActiveProject";
import { JournalForm } from "./JournalForm";
import type { JournalDefaults } from "./JournalForm";

export interface JournalFilterChange {
  host_id?: string;
  port_id?: string;
  category?: string;
  tag?: string;
  tool?: string;
}

interface Props {
  projectId: string;
  entry: JournalEntry;
  canEdit: boolean;
  /** When given, host/port/category/tag/tool become shortcuts that filter the list. */
  onFilter?: (change: JournalFilterChange) => void;
}

const isBuiltin = (c: string) => (JOURNAL_CATEGORIES as readonly string[]).includes(c);

function Chip({ children }: { children: React.ReactNode }) {
  return <span className="inline-flex items-center gap-1 rounded border border-border px-1.5 py-0.5 text-xs">{children}</span>;
}

/** One entry of the journal. Editing and deleting live here so every list behaves the same. */
export function JournalEntryCard({ projectId, entry: e, canEdit, onFilter }: Props) {
  const { t } = useTranslation(["journal", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [flagging, setFlagging] = useState(false);
  const { project } = useActiveProject();
  const isCtf = !!project?.is_ctf && project.id === projectId;

  const remove = useMutation({
    mutationFn: () => send("DELETE", `/projects/${projectId}/journal/${e.id}`),
    onSuccess: async () => {
      setDeleting(false);
      await invalidateProjectData(qc, projectId);
    },
  });

  const images = e.attachments.filter((a) => a.previewable);
  const files = e.attachments.filter((a) => !a.previewable);
  const hasDetails = !!(e.command || e.output || e.findings || files.length);
  const base = `/api/projects/${projectId}/journal/${e.id}/attachments`;
  const defaults: JournalDefaults = {};

  return (
    <li className="rounded-lg border border-border bg-surface p-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          {onFilter ? (
            <button type="button" onClick={() => onFilter({ category: e.category })} title={t("journal:filters.allCategories")}>
              <Badge tone="info">{isBuiltin(e.category) ? t(`journal:category.${e.category}`) : e.category}</Badge>
            </button>
          ) : (
            <Badge tone="info">{isBuiltin(e.category) ? t(`journal:category.${e.category}`) : e.category}</Badge>
          )}
          <h3 className="min-w-0 break-words font-medium">{e.title}</h3>
          {!e.in_report && <Badge>{t("journal:card.notInReport")}</Badge>}
          {e.tool && (
            <button type="button" disabled={!onFilter} onClick={() => onFilter?.({ tool: e.tool ?? "" })}>
              <Badge>{e.tool}</Badge>
            </button>
          )}
        </div>
        <time className="text-xs text-muted" dateTime={e.occurred_at}>
          {formatDateTime(e.occurred_at)}
        </time>
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        {e.target_label && (
          <Chip>
            {e.host_id ? (
              <Link className="font-mono text-accent underline" to={`/hosts/${e.host_id}`} title={t("journal:card.openHost")}>
                {e.target_label}
              </Link>
            ) : (
              <span className="font-mono">
                {e.target_label} <span className="text-muted">{t("journal:card.removedAsset")}</span>
              </span>
            )}
            {onFilter && e.host_id && (
              <button type="button" className="text-muted hover:text-accent" title={t("journal:card.filterHost")} aria-label={t("journal:card.filterHost")} onClick={() => onFilter({ host_id: e.host_id ?? "" })}>
                ⌖
              </button>
            )}
          </Chip>
        )}
        {e.port_label && (
          <Chip>
            {e.port_id ? (
              <Link className="font-mono text-accent underline" to={`/ports/${e.port_id}`} title={t("journal:card.openPort")}>
                {e.port_label}
              </Link>
            ) : (
              <span className="font-mono">
                {e.port_label} <span className="text-muted">{t("journal:card.removedAsset")}</span>
              </span>
            )}
            {onFilter && e.port_id && (
              <button type="button" className="text-muted hover:text-accent" title={t("journal:card.filterPort")} aria-label={t("journal:card.filterPort")} onClick={() => onFilter({ port_id: e.port_id ?? "" })}>
                ⌖
              </button>
            )}
          </Chip>
        )}
        {e.vulnerability_id && (
          <Chip>
            <Link className="text-accent underline" to={`/vulnerabilities/${e.vulnerability_id}`}>
              {t("journal:card.openVulnerability")}
            </Link>
          </Chip>
        )}
        {e.finding_id && (
          <Chip>
            <Link className="text-accent underline" to={`/findings/${e.finding_id}`}>
              {t("journal:card.openFinding")}
            </Link>
          </Chip>
        )}
        {e.tags.map((tag) => (
          <button key={tag} type="button" disabled={!onFilter} onClick={() => onFilter?.({ tag })}>
            <Chip>#{tag}</Chip>
          </button>
        ))}
      </div>

      {e.description && (
        <div className="mt-2 text-sm">
          <Markdown>{e.description}</Markdown>
        </div>
      )}

      {images.length > 0 && (
        <ul className="mt-2 flex flex-wrap gap-2" aria-label={t("journal:card.screenshots")}>
          {images.map((a) => (
            <li key={a.id}>
              <a href={`${base}/${a.id}/file?inline=true`} target="_blank" rel="noopener noreferrer" title={a.original_filename}>
                <img src={`${base}/${a.id}/file?inline=true`} alt={a.original_filename} loading="lazy" className="max-h-40 rounded border border-border" />
              </a>
            </li>
          ))}
        </ul>
      )}

      {hasDetails && (
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer text-xs text-accent">{t("journal:card.details")}</summary>
          <div className="mt-2 space-y-3">
            {e.command && (
              <div>
                <div className="mb-1 flex items-center justify-between text-xs text-muted">
                  <span>{t("journal:card.command")}</span>
                  <CopyButton text={e.command} />
                </div>
                <pre className="overflow-x-auto rounded border border-border bg-bg p-2 font-mono text-xs">{e.command}</pre>
              </div>
            )}
            {e.output && (
              <div>
                <div className="mb-1 flex items-center justify-between text-xs text-muted">
                  <span>{t("journal:card.output")}</span>
                  <CopyButton text={e.output} />
                </div>
                <pre className="max-h-72 overflow-auto rounded border border-border bg-bg p-2 font-mono text-xs">{e.output}</pre>
              </div>
            )}
            {e.findings && (
              <div>
                <div className="mb-1 text-xs text-muted">{t("journal:card.findings")}</div>
                <Markdown>{e.findings}</Markdown>
              </div>
            )}
            {files.length > 0 && (
              <div>
                <div className="mb-1 text-xs text-muted">{t("journal:card.attachments")}</div>
                <ul className="space-y-2">
                  {files.map((a) => (
                    <li key={a.id} className="text-xs">
                      <a className="text-accent underline" href={`${base}/${a.id}/file`} download>
                        {a.original_filename}
                      </a>{" "}
                      <span className="text-muted">({Math.max(1, Math.round(a.size_bytes / 1024))} KB)</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </details>
      )}

      <div className="mt-2 flex items-center justify-between text-xs text-muted">
        <span>{e.author_name ? t("journal:card.by", { name: e.author_name }) : ""}</span>
        {canEdit && (
          <span className="flex gap-1">
            {isCtf && (
              <Button small variant="ghost" onClick={() => setFlagging(true)}>
                {t("journal:card.recordFlag")}
              </Button>
            )}
            <Button small variant="ghost" onClick={() => setEditing(true)}>
              {t("common:actions.edit")}
            </Button>
            <Button small variant="ghost" onClick={() => setDeleting(true)}>
              {t("common:actions.delete")}
            </Button>
          </span>
        )}
      </div>
      {remove.error && <Alert>{errorText(remove.error)}</Alert>}
      {editing && <JournalForm projectId={projectId} entry={e} defaults={defaults} onClose={() => setEditing(false)} />}
      {flagging && <FlagForm projectId={projectId} defaults={{ journal_entry_id: e.id, host_id: e.host_id ?? "" }} onClose={() => setFlagging(false)} />}
      {deleting && (
        <ConfirmDialog
          title={t("journal:deleteTitle")}
          body={t("journal:deleteBody")}
          busy={remove.isPending}
          onCancel={() => setDeleting(false)}
          onConfirm={() => remove.mutate()}
        />
      )}
    </li>
  );
}
