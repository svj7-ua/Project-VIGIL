import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send, upload } from "../lib/api";
import { useErrorText } from "../lib/errors";
import { formatDateTime } from "../lib/format";
import { invalidateProjectData } from "../lib/hooks";
import type { Evidence } from "../lib/types";
import { Alert } from "./ui/Alert";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";
import { Field, Input, Textarea } from "./ui/Field";
import { ConfirmDialog, Modal } from "./ui/Modal";
import { Loading, QueryError } from "./ui/States";

export interface EvidenceParent {
  kind: "finding" | "vulnerability";
  id: string;
}

const base = (projectId: string, p: EvidenceParent) =>
  `/projects/${projectId}/${p.kind === "finding" ? "findings" : "vulnerabilities"}/${p.id}/evidence`;

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function AddEvidence({
  projectId,
  parent,
  mode,
  onClose,
}: {
  projectId: string;
  parent: EvidenceParent;
  mode: "text" | "file";
  onClose: () => void;
}) {
  const { t } = useTranslation(["evidence", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [file, setFile] = useState<File | null>(null);

  const save = useMutation({
    mutationFn: () => {
      if (mode === "text") return send(`POST`, base(projectId, parent), { title, content });
      const form = new FormData();
      form.set("title", title);
      form.set("file", file as File);
      return upload(`${base(projectId, parent)}/file`, form);
    },
    onSuccess: async () => {
      await invalidateProjectData(qc, projectId);
      onClose();
    },
  });
  const ready = title.trim() && (mode === "text" ? content.trim() : file);

  return (
    <Modal title={mode === "text" ? t("evidence:addText") : t("evidence:addFile")} onClose={onClose}>
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (ready) save.mutate();
        }}
      >
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        <Field label={t("evidence:fields.title")} htmlFor="ev-title">
          <Input id="ev-title" value={title} maxLength={300} onChange={(e) => setTitle(e.target.value)} />
        </Field>
        {mode === "text" ? (
          <Field label={t("evidence:fields.content")} htmlFor="ev-content">
            <Textarea
              id="ev-content"
              rows={8}
              className="font-mono text-xs"
              value={content}
              onChange={(e) => setContent(e.target.value)}
            />
          </Field>
        ) : (
          <Field label={t("evidence:fields.file")} htmlFor="ev-file" hint={t("evidence:allowed")}>
            <Input id="ev-file" type="file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </Field>
        )}
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("common:actions.cancel")}</Button>
          <Button type="submit" variant="primary" disabled={!ready || save.isPending}>
            {save.isPending && mode === "file" ? t("evidence:uploading") : t("common:actions.save")}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function EvidencePanel({
  projectId,
  parent,
  canEdit,
}: {
  projectId: string;
  parent: EvidenceParent;
  canEdit: boolean;
}) {
  const { t } = useTranslation(["evidence", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [adding, setAdding] = useState<"text" | "file" | null>(null);
  const [deleting, setDeleting] = useState<Evidence | null>(null);

  const query = useQuery({
    queryKey: ["evidence", projectId, parent.kind, parent.id],
    queryFn: () => api<Evidence[]>(base(projectId, parent)),
  });
  const remove = useMutation({
    mutationFn: (e: Evidence) => send("DELETE", `/projects/${projectId}/evidence/${e.id}`),
    onSuccess: async () => {
      setDeleting(null);
      await invalidateProjectData(qc, projectId);
    },
  });

  const fileUrl = (e: Evidence, inline = false) =>
    `/api/projects/${projectId}/evidence/${e.id}/file${inline ? "?inline=true" : ""}`;

  return (
    <section aria-label={t("evidence:title")} className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">{t("evidence:title")}</h2>
        {canEdit && (
          <div className="flex gap-2">
            <Button small onClick={() => setAdding("text")}>
              {t("evidence:addText")}
            </Button>
            <Button small variant="primary" onClick={() => setAdding("file")}>
              {t("evidence:addFile")}
            </Button>
          </div>
        )}
      </div>
      {remove.error && <Alert>{errorText(remove.error)}</Alert>}
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.length === 0 ? (
        <p className="text-sm text-muted">{t("evidence:empty")}</p>
      ) : (
        <ul className="grid gap-3 md:grid-cols-2">
          {query.data.map((e) => (
            <li key={e.id} className="space-y-2 rounded border border-border bg-surface p-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-medium">{e.title}</div>
                  <div className="text-xs text-muted">{formatDateTime(e.created_at)}</div>
                </div>
                <Badge>{t(`evidence:kind.${e.kind}`)}</Badge>
              </div>
              {e.kind === "text" && (
                <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded bg-surface-2 p-2 font-mono text-xs">
                  {e.content}
                </pre>
              )}
              {e.attachment?.previewable && (
                <a href={fileUrl(e, true)} target="_blank" rel="noopener noreferrer">
                  <img
                    src={fileUrl(e, true)}
                    alt={e.title}
                    loading="lazy"
                    className="max-h-48 rounded border border-border object-contain"
                  />
                </a>
              )}
              {e.attachment && (
                <div className="text-xs text-muted">
                  <div className="break-all">
                    {e.attachment.original_filename} · {formatSize(e.attachment.size_bytes)}
                  </div>
                  <div className="break-all font-mono" title={t("evidence:hash")}>
                    {e.attachment.sha256.slice(0, 16)}…
                  </div>
                </div>
              )}
              <div className="flex gap-1">
                {e.attachment && (
                  <a
                    href={fileUrl(e)}
                    download
                    className="rounded border border-border bg-surface-2 px-2 py-1 text-xs hover:border-accent"
                  >
                    {t("evidence:download")}
                  </a>
                )}
                {canEdit && (
                  <Button small variant="danger" onClick={() => setDeleting(e)}>
                    {t("common:actions.delete")}
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      {adding && (
        <AddEvidence projectId={projectId} parent={parent} mode={adding} onClose={() => setAdding(null)} />
      )}
      {deleting && (
        <ConfirmDialog
          title={t("evidence:deleteTitle", { name: deleting.title })}
          busy={remove.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() => remove.mutate(deleting)}
        />
      )}
    </section>
  );
}
