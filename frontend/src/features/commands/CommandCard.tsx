import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { CopyButton } from "../../components/CopyButton";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Field";
import { ConfirmDialog } from "../../components/ui/Modal";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import { fillPlaceholders } from "../../lib/placeholders";
import { JOURNAL_CATEGORIES } from "../../lib/types";
import type { SavedCommand } from "../../lib/types";
import { CommandForm } from "./CommandForm";

interface Props {
  projectId: string;
  command: SavedCommand;
  canEdit: boolean;
  /** Values that pre-fill placeholders (e.g. TARGET and PORT of the host being viewed). */
  context?: Record<string, string>;
}

/** A saved command: documented, copyable, never executed. */
export function CommandCard({ projectId, command: c, canEdit, context = {} }: Props) {
  const { t } = useTranslation(["commands", "common", "journal"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(c.parameters.map((p) => [p.name, context[p.name] ?? p.default ?? ""])),
  );

  const remove = useMutation({
    mutationFn: () => send("DELETE", `/projects/${projectId}/commands/${c.id}`),
    onSuccess: async () => {
      setDeleting(false);
      await invalidateProjectData(qc, projectId);
    },
  });

  const filled = fillPlaceholders(c.syntax, values);
  const hasValues = c.parameters.length > 0;
  const category = c.category && (JOURNAL_CATEGORIES as readonly string[]).includes(c.category) ? t(`journal:category.${c.category}`) : c.category;

  return (
    <li className="rounded-lg border border-border bg-surface p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <h3 className="font-medium">{c.name}</h3>
          {c.tool && <Badge>{c.tool}</Badge>}
          {category && <Badge tone="info">{category}</Badge>}
        </div>
        {canEdit && (
          <span className="flex gap-1">
            <Button small variant="ghost" onClick={() => setEditing(true)}>
              {t("common:actions.edit")}
            </Button>
            <Button small variant="ghost" onClick={() => setDeleting(true)}>
              {t("common:actions.delete")}
            </Button>
          </span>
        )}
      </div>
      {c.description && <p className="mt-1 text-sm text-muted">{c.description}</p>}

      <div className="mt-2 flex items-start gap-2">
        <pre className="min-w-0 flex-1 overflow-x-auto rounded border border-border bg-bg p-2 font-mono text-xs">{filled}</pre>
        <CopyButton text={filled} />
      </div>

      {hasValues && (
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer text-xs text-accent">{t("commands:card.parameters")}</summary>
          <dl className="mt-2 grid gap-2 sm:grid-cols-2">
            {c.parameters.map((p) => (
              <div key={p.name}>
                <dt className="text-xs">
                  <span className="font-mono text-accent">&lt;{p.name}&gt;</span>
                  {p.description && <span className="ml-1 text-muted">{p.description}</span>}
                </dt>
                <dd>
                  <Input
                    aria-label={p.name}
                    value={values[p.name] ?? ""}
                    onChange={(e) => setValues((v) => ({ ...v, [p.name]: e.target.value }))}
                    className="font-mono text-xs"
                  />
                </dd>
              </div>
            ))}
          </dl>
        </details>
      )}

      {c.expected_output && (
        <p className="mt-2 text-xs text-muted">
          <span className="font-medium">{t("commands:card.expected")}:</span> {c.expected_output}
        </p>
      )}
      {c.tags.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {c.tags.map((tag) => (
            <Badge key={tag}>#{tag}</Badge>
          ))}
        </div>
      )}
      {remove.error && <Alert>{errorText(remove.error)}</Alert>}
      {editing && <CommandForm projectId={projectId} command={c} onClose={() => setEditing(false)} />}
      {deleting && (
        <ConfirmDialog
          title={t("commands:deleteTitle", { name: c.name })}
          busy={remove.isPending}
          onCancel={() => setDeleting(false)}
          onConfirm={() => remove.mutate()}
        />
      )}
    </li>
  );
}
