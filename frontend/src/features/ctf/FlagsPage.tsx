import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { CopyButton } from "../../components/CopyButton";
import { Markdown } from "../../components/Markdown";
import { RequireProject } from "../../components/RequireProject";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/Modal";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { invalidateProjectData } from "../../lib/hooks";
import { canEditProject } from "../../lib/permissions";
import type { CtfFlag, Project } from "../../lib/types";
import { FlagForm } from "./FlagForm";

export function FlagCard({ projectId, flag, canEdit }: { projectId: string; flag: CtfFlag; canEdit: boolean }) {
  const { t } = useTranslation(["ctf", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [shown, setShown] = useState(false);
  const remove = useMutation({
    mutationFn: () => send("DELETE", `/projects/${projectId}/flags/${flag.id}`),
    onSuccess: async () => {
      setDeleting(false);
      await invalidateProjectData(qc, projectId);
    },
  });

  return (
    <li className="rounded-lg border border-border bg-surface p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={flag.kind === "root" ? "crit" : flag.kind === "user" ? "good" : "info"}>{t(`ctf:flags.kind.${flag.kind}`)}</Badge>
          <h3 className="font-medium">{flag.name || t(`ctf:flags.kind.${flag.kind}`)}</h3>
          {flag.target_label && (
            <span className="font-mono text-xs text-muted">
              {flag.host_id ? (
                <Link className="text-accent underline" to={`/hosts/${flag.host_id}`}>
                  {flag.target_label}
                </Link>
              ) : (
                flag.target_label
              )}
            </span>
          )}
        </div>
        <time className="text-xs text-muted" dateTime={flag.captured_at}>
          {formatDateTime(flag.captured_at)}
        </time>
      </div>
      {flag.value && (
        <div className="mt-2 flex items-center gap-2">
          <code className="min-w-0 flex-1 truncate rounded border border-border bg-bg px-2 py-1 font-mono text-xs">
            {shown ? flag.value : "•".repeat(Math.min(32, flag.value.length))}
          </code>
          <Button small variant="ghost" onClick={() => setShown((s) => !s)}>
            {shown ? t("ctf:flags.hide") : t("ctf:flags.show")}
          </Button>
          <CopyButton text={flag.value} />
        </div>
      )}
      {flag.location && (
        <p className="mt-2 text-sm">
          <span className="text-muted">{t("ctf:flags.fields.location")}: </span>
          <code className="font-mono text-xs">{flag.location}</code>
        </p>
      )}
      {flag.method && (
        <div className="mt-2">
          <div className="text-xs text-muted">{t("ctf:flags.fields.method")}</div>
          <Markdown>{flag.method}</Markdown>
        </div>
      )}
      <div className="mt-2 flex items-center justify-between text-xs">
        {flag.journal_entry_id ? (
          <Link className="text-accent underline" to="/journal">
            {t("ctf:flags.linkedEntry")}
          </Link>
        ) : (
          <span />
        )}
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
      {remove.error && <Alert>{errorText(remove.error)}</Alert>}
      {editing && <FlagForm projectId={projectId} flag={flag} onClose={() => setEditing(false)} />}
      {deleting && (
        <ConfirmDialog
          title={t("ctf:flags.deleteTitle")}
          body={t("ctf:flags.deleteBody")}
          busy={remove.isPending}
          onCancel={() => setDeleting(false)}
          onConfirm={() => remove.mutate()}
        />
      )}
    </li>
  );
}

function Flags({ project }: { project: Project }) {
  const { t } = useTranslation(["ctf", "common"]);
  const canEdit = canEditProject(project);
  const [creating, setCreating] = useState(false);
  const query = useQuery({
    queryKey: ["flags", project.id],
    queryFn: () => api<CtfFlag[]>(`/projects/${project.id}/flags`),
  });
  const kinds = new Set((query.data ?? []).map((f) => f.kind));

  return (
    <>
      {!project.is_ctf && <p className="mb-3 rounded border border-border bg-surface-2 p-3 text-sm text-muted">{t("ctf:flags.notCtf")}</p>}
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Badge tone={kinds.has("user") ? "good" : "neutral"}>
          {kinds.has("user") ? "✓" : "○"} {t("ctf:flags.kind.user")}
        </Badge>
        <Badge tone={kinds.has("root") ? "crit" : "neutral"}>
          {kinds.has("root") ? "✓" : "○"} {t("ctf:flags.kind.root")}
        </Badge>
        {canEdit && (
          <Button variant="primary" className="ml-auto" onClick={() => setCreating(true)}>
            {t("ctf:flags.new")}
          </Button>
        )}
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.length === 0 ? (
        <p className="rounded border border-dashed border-border p-6 text-center text-sm text-muted">{t("ctf:flags.empty")}</p>
      ) : (
        <ul className="space-y-2">
          {query.data.map((f) => (
            <FlagCard key={f.id} projectId={project.id} flag={f} canEdit={canEdit} />
          ))}
        </ul>
      )}
      {creating && <FlagForm projectId={project.id} onClose={() => setCreating(false)} />}
    </>
  );
}

export function FlagsPage() {
  const { t } = useTranslation("ctf");
  return (
    <section>
      <PageHeader title={t("flags.title")} />
      <RequireProject>{(p) => <Flags project={p} />}</RequireProject>
    </section>
  );
}
