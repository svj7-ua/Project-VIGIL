import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, qs, send } from "../lib/api";
import { useErrorText } from "../lib/errors";
import { formatDateTime } from "../lib/format";
import { invalidateProjectData } from "../lib/hooks";
import type { Note, Page } from "../lib/types";
import { Markdown } from "./Markdown";
import { Alert } from "./ui/Alert";
import { Button } from "./ui/Button";
import { Textarea } from "./ui/Field";
import { ConfirmDialog } from "./ui/Modal";
import { Loading, QueryError } from "./ui/States";

export type NoteTarget =
  | { host_id: string }
  | { port_id: string }
  | { vulnerability_id: string }
  | { finding_id: string }
  | { project_level: true };

interface Props {
  projectId: string;
  target: NoteTarget;
  canWrite: boolean;
}

/** Notes of one asset (or of the project itself), with Markdown rendering. */
export function NotesPanel({ projectId, target, canWrite }: Props) {
  const { t } = useTranslation(["notes", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [draft, setDraft] = useState("");
  const [editing, setEditing] = useState<{ id: string; body: string } | null>(null);
  const [deleting, setDeleting] = useState<Note | null>(null);

  const query = useQuery({
    queryKey: ["notes", projectId, JSON.stringify(target)],
    queryFn: () => api<Page<Note>>(`/projects/${projectId}/notes${qs({ ...target, limit: 100 })}`),
  });
  const done = () => invalidateProjectData(qc, projectId);

  const add = useMutation({
    mutationFn: () => {
      const body: Record<string, unknown> = { body: draft };
      if (!("project_level" in target)) Object.assign(body, target);
      return send("POST", `/projects/${projectId}/notes`, body);
    },
    onSuccess: async () => {
      setDraft("");
      await done();
    },
  });
  const save = useMutation({
    mutationFn: (n: { id: string; body: string }) =>
      send("PATCH", `/projects/${projectId}/notes/${n.id}`, { body: n.body }),
    onSuccess: async () => {
      setEditing(null);
      await done();
    },
  });
  const remove = useMutation({
    mutationFn: (n: Note) => send("DELETE", `/projects/${projectId}/notes/${n.id}`),
    onSuccess: async () => {
      setDeleting(null);
      await done();
    },
  });

  const error = add.error ?? save.error ?? remove.error;
  return (
    <section aria-label={t("notes:title")} className="space-y-3">
      <h2 className="font-semibold">{t("notes:title")}</h2>
      {error && <Alert>{errorText(error)}</Alert>}
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.items.length === 0 ? (
        <p className="text-sm text-muted">{t("notes:empty")}</p>
      ) : (
        <ul className="space-y-2">
          {query.data.items.map((n) => (
            <li key={n.id} className="rounded border border-border bg-surface p-3">
              {editing?.id === n.id ? (
                <div className="space-y-2">
                  <Textarea
                    aria-label={t("notes:title")}
                    rows={4}
                    value={editing.body}
                    onChange={(e) => setEditing({ id: n.id, body: e.target.value })}
                  />
                  <div className="flex gap-2">
                    <Button
                      small
                      variant="primary"
                      disabled={save.isPending || !editing.body.trim()}
                      onClick={() => save.mutate(editing)}
                    >
                      {t("common:actions.save")}
                    </Button>
                    <Button small onClick={() => setEditing(null)}>
                      {t("common:actions.cancel")}
                    </Button>
                  </div>
                </div>
              ) : (
                <>
                  <Markdown>{n.body}</Markdown>
                  <div className="mt-2 flex items-center justify-between text-xs text-muted">
                    <span>
                      {t("notes:by", {
                        name: n.author_name ?? "—",
                        date: formatDateTime(n.created_at),
                      })}
                      {n.updated_at !== n.created_at && ` ${t("notes:edited")}`}
                    </span>
                    {n.can_edit && (
                      <span className="flex gap-1">
                        <Button small variant="ghost" onClick={() => setEditing({ id: n.id, body: n.body })}>
                          {t("common:actions.edit")}
                        </Button>
                        <Button small variant="ghost" onClick={() => setDeleting(n)}>
                          {t("common:actions.delete")}
                        </Button>
                      </span>
                    )}
                  </div>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      {canWrite && (
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (draft.trim()) add.mutate();
          }}
        >
          <Textarea
            aria-label={t("notes:placeholder")}
            placeholder={t("notes:placeholder")}
            rows={3}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <p className="text-xs text-muted">{t("notes:markdownHint")}</p>
          <Button type="submit" variant="primary" disabled={add.isPending || !draft.trim()}>
            {t("notes:add")}
          </Button>
        </form>
      )}
      {deleting && (
        <ConfirmDialog
          title={t("notes:deleteTitle")}
          busy={remove.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() => remove.mutate(deleting)}
        />
      )}
    </section>
  );
}
