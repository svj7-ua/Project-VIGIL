import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Alert } from "../../components/ui/Alert";
import { Badge, EnumBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { DataTable, Pagination } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { Input, Select } from "../../components/ui/Field";
import { ConfirmDialog } from "../../components/ui/Modal";
import { Loading, QueryError } from "../../components/ui/States";
import { api, qs, send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData, useDebounced, useInitialParam } from "../../lib/hooks";
import { TARGET_TYPES } from "../../lib/types";
import type { Page, Target, TargetType } from "../../lib/types";
import { TargetForm } from "./TargetForm";

const LIMIT = 25;

export function TargetsPanel({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const { t } = useTranslation(["hosts", "common", "enums"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [q, setQ] = useState(useInitialParam("q"));
  const [type, setType] = useState<TargetType | "">("");
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState<Target | "new" | null>(null);
  const [deleting, setDeleting] = useState<Target | null>(null);
  const search = useDebounced(q);

  const query = useQuery({
    queryKey: ["targets", projectId, search, type, offset],
    queryFn: () =>
      api<Page<Target>>(`/projects/${projectId}/targets${qs({ q: search, type, limit: LIMIT, offset })}`),
  });
  const remove = useMutation({
    mutationFn: (target: Target) => send("DELETE", `/projects/${projectId}/targets/${target.id}`),
    onSuccess: async () => {
      setDeleting(null);
      await invalidateProjectData(qc, projectId);
    },
  });

  const columns: Column<Target>[] = [
    { key: "type", header: t("hosts:scope.fields.type"), cell: (x) => <EnumBadge kind="targetType" value={x.type} /> },
    {
      key: "value",
      header: t("hosts:scope.fields.value"),
      cell: (x) => (
        <div>
          <span className="font-mono text-xs">{x.value}</span>
          {x.label && <div className="text-xs text-muted">{x.label}</div>}
        </div>
      ),
    },
    {
      key: "scope",
      header: t("hosts:scope.fields.inScope"),
      cell: (x) => (
        <Badge tone={x.in_scope ? "good" : "warn"}>
          {x.in_scope ? t("hosts:scope.inScope") : t("hosts:scope.outOfScope")}
        </Badge>
      ),
    },
    ...(canEdit
      ? [
          {
            key: "actions",
            header: "",
            className: "text-right",
            cell: (x: Target) => (
              <div className="flex justify-end gap-1">
                <Button small onClick={() => setEditing(x)}>
                  {t("common:actions.edit")}
                </Button>
                <Button small variant="danger" onClick={() => setDeleting(x)}>
                  {t("common:actions.delete")}
                </Button>
              </div>
            ),
          },
        ]
      : []),
  ];

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input
          aria-label={t("hosts:scope.search")}
          placeholder={t("hosts:scope.search")}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOffset(0);
          }}
          className="max-w-xs"
        />
        <Select
          aria-label={t("hosts:scope.fields.type")}
          value={type}
          onChange={(e) => {
            setType(e.target.value as TargetType | "");
            setOffset(0);
          }}
          className="max-w-[12rem]"
        >
          <option value="">{t("hosts:scope.allTypes")}</option>
          {TARGET_TYPES.map((x) => (
            <option key={x} value={x}>
              {t(`enums:targetType.${x}`)}
            </option>
          ))}
        </Select>
        {canEdit && (
          <Button variant="primary" className="ml-auto" onClick={() => setEditing("new")}>
            {t("hosts:scope.new")}
          </Button>
        )}
      </div>
      {remove.error && (
        <div className="mb-3">
          <Alert>{errorText(remove.error)}</Alert>
        </div>
      )}
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={query.data.items}
            rowKey={(x) => x.id}
            caption={t("hosts:tabs.scope")}
            empty={t("hosts:scope.empty")}
          />
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
      {editing && (
        <TargetForm
          projectId={projectId}
          target={editing === "new" ? undefined : editing}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <ConfirmDialog
          title={t("common:confirm.deleteTitle", { name: deleting.value })}
          busy={remove.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() => remove.mutate(deleting)}
        />
      )}
    </div>
  );
}
