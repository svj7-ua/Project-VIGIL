import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { CopyButton } from "../../components/CopyButton";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { DataTable } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { ConfirmDialog } from "../../components/ui/Modal";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import type { Credential } from "../../lib/types";
import { CredentialForm } from "./CredentialForm";

/** The secret is hidden until the user asks to see it; only the button reveals it. */
function Secret({ value }: { value: string }) {
  const { t } = useTranslation("credentials");
  const [shown, setShown] = useState(false);
  if (!value) return <span className="text-muted">—</span>;
  return (
    <div className="flex flex-wrap items-start gap-1">
      <code className={`min-w-[7rem] font-mono text-xs ${shown ? "max-w-[16rem] break-all" : "whitespace-nowrap"}`}>{shown ? value : "••••••••"}</code>
      <Button small variant="ghost" aria-pressed={shown} onClick={() => setShown((s) => !s)}>
        {shown ? t("hide") : t("reveal")}
      </Button>
      <CopyButton text={value} />
    </div>
  );
}

interface Props {
  projectId: string;
  rows: Credential[];
  canEdit: boolean;
  empty: string;
  /** The host/port columns are redundant on a page that is already about one host. */
  hideTarget?: boolean;
}

export function CredentialsTable({ projectId, rows, canEdit, empty, hideTarget }: Props) {
  const { t } = useTranslation(["credentials", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Credential | null>(null);
  const [deleting, setDeleting] = useState<Credential | null>(null);
  const remove = useMutation({
    mutationFn: (c: Credential) => send("DELETE", `/projects/${projectId}/credentials/${c.id}`),
    onSuccess: async () => {
      setDeleting(null);
      await invalidateProjectData(qc, projectId);
    },
  });

  const columns: Column<Credential>[] = [
    { key: "user", header: t("credentials:fields.username"), cell: (c) => <span className="font-mono text-xs">{c.username || "—"}</span> },
    { key: "secret", header: t("credentials:fields.secret"), cell: (c) => <Secret value={c.secret} /> },
    {
      key: "kind",
      header: t("credentials:fields.kind"),
      cell: (c) => (
        <div className="space-y-0.5">
          <Badge>{t(`credentials:kind.${c.kind}`, { defaultValue: c.kind })}</Badge>
          {c.hash_type && <div className="text-xs text-muted">{c.hash_type}</div>}
        </div>
      ),
    },
    ...(hideTarget
      ? []
      : [
          {
            key: "target",
            header: t("credentials:fields.target"),
            cell: (c: Credential) =>
              c.target_label ? (
                <span className="font-mono text-xs">
                  {c.host_id ? (
                    <Link className="text-accent underline" to={`/hosts/${c.host_id}`}>
                      {c.target_label}
                    </Link>
                  ) : (
                    c.target_label
                  )}
                  {c.port_label && (c.port_id ? <Link className="text-accent underline" to={`/ports/${c.port_id}`}>{`:${c.port_label}`}</Link> : `:${c.port_label}`)}
                </span>
              ) : (
                <span className="text-muted">—</span>
              ),
          },
        ]),
    {
      key: "source",
      header: t("credentials:fields.source"),
      cell: (c) => (
        <div className="max-w-[16rem] text-xs">
          {c.source || <span className="text-muted">—</span>}
          {c.notes && <div className="mt-0.5 text-muted">{c.notes}</div>}
        </div>
      ),
    },
    {
      key: "validated",
      header: t("credentials:fields.validated"),
      cell: (c) => <Badge tone={c.validated ? "good" : "neutral"}>{c.validated ? t("credentials:validated") : t("credentials:unverified")}</Badge>,
    },
    ...(canEdit
      ? [
          {
            key: "actions",
            header: "",
            className: "text-right",
            cell: (c: Credential) => (
              <div className="flex justify-end gap-1">
                <Button small onClick={() => setEditing(c)}>
                  {t("common:actions.edit")}
                </Button>
                <Button small variant="danger" onClick={() => setDeleting(c)}>
                  {t("common:actions.delete")}
                </Button>
              </div>
            ),
          },
        ]
      : []),
  ];

  return (
    <>
      {remove.error && <Alert>{errorText(remove.error)}</Alert>}
      <DataTable columns={columns} rows={rows} rowKey={(c) => c.id} caption={t("credentials:title")} empty={empty} />
      {editing && <CredentialForm projectId={projectId} credential={editing} onClose={() => setEditing(null)} />}
      {deleting && (
        <ConfirmDialog
          title={t("credentials:deleteTitle")}
          busy={remove.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() => remove.mutate(deleting)}
        />
      )}
    </>
  );
}
