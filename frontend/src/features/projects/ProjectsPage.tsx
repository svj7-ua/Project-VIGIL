import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Alert } from "../../components/ui/Alert";
import { Badge, EnumBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { DataTable } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { Input, Select } from "../../components/ui/Field";
import { ConfirmDialog } from "../../components/ui/Modal";
import { Loading, PageHeader } from "../../components/ui/States";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { formatDate } from "../../lib/format";
import { PROJECT_STATUSES } from "../../lib/types";
import type { Project, ProjectStatus } from "../../lib/types";
import { projectsQueryKey, useActiveProject } from "./ActiveProject";
import { ProjectForm } from "./ProjectForm";

export function ProjectsPage() {
  const { t } = useTranslation(["projects", "common", "enums"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const { projects, project: active, loading, setProjectId } = useActiveProject();

  const [editing, setEditing] = useState<Project | "new" | null>(null);
  const [deleting, setDeleting] = useState<Project | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<ProjectStatus | "">("");

  const archive = useMutation({
    mutationFn: (p: Project) => send<Project>("PATCH", `/projects/${p.id}`, { status: "archived" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: projectsQueryKey }),
  });
  const unarchive = useMutation({
    mutationFn: (p: Project) => send<Project>("POST", `/projects/${p.id}/unarchive`),
    onSuccess: () => qc.invalidateQueries({ queryKey: projectsQueryKey }),
  });
  const remove = useMutation({
    mutationFn: (p: Project) => send("DELETE", `/projects/${p.id}`),
    onSuccess: () => {
      setDeleting(null);
      return qc.invalidateQueries({ queryKey: projectsQueryKey });
    },
  });

  const shown = projects.filter(
    (p) =>
      (!status || p.status === status) &&
      (!q || p.name.toLowerCase().includes(q.toLowerCase())),
  );

  const columns: Column<Project>[] = [
    {
      key: "name",
      header: t("projects:fields.name"),
      cell: (p) => (
        <div>
          <span className="font-medium">{p.name}</span>
          {active?.id === p.id && (
            <span className="ml-2">
              <Badge tone="accent">{t("projects:active")}</Badge>
            </span>
          )}
          {p.client && <div className="text-xs text-muted">{p.client}</div>}
        </div>
      ),
    },
    { key: "status", header: t("projects:fields.status"), cell: (p) => <EnumBadge kind="projectStatus" value={p.status} /> },
    {
      key: "dates",
      header: t("projects:fields.startDate"),
      cell: (p) => (
        <span className="text-muted">
          {formatDate(p.start_date)}
          {p.end_date ? ` → ${formatDate(p.end_date)}` : ""}
        </span>
      ),
    },
    { key: "role", header: "", cell: (p) => <span className="text-xs text-muted">{t(`projects:role.${p.role}`)}</span> },
    {
      key: "actions",
      header: "",
      className: "text-right",
      cell: (p) => (
        <div className="flex justify-end gap-1">
          {active?.id !== p.id && (
            <Button small onClick={() => setProjectId(p.id)}>
              {t("projects:setActive")}
            </Button>
          )}
          {p.role !== "viewer" && p.status !== "archived" && (
            <Button small onClick={() => setEditing(p)}>
              {t("common:actions.edit")}
            </Button>
          )}
          {p.role !== "viewer" && p.status === "archived" && (
            <Button
              small
              disabled={unarchive.isPending}
              title={
                p.status_before_archive
                  ? t("projects:unarchiveTo", { status: t(`enums:projectStatus.${p.status_before_archive}`) })
                  : undefined
              }
              onClick={() => unarchive.mutate(p)}
            >
              {t("common:actions.unarchive")}
            </Button>
          )}
          {p.role !== "viewer" && p.status !== "archived" && (
            <Button small disabled={archive.isPending} onClick={() => archive.mutate(p)}>
              {t("common:actions.archive")}
            </Button>
          )}
          {p.role === "owner" && (
            <Button small variant="danger" onClick={() => setDeleting(p)}>
              {t("common:actions.delete")}
            </Button>
          )}
        </div>
      ),
    },
  ];

  return (
    <section>
      <PageHeader
        title={t("projects:title")}
        actions={
          <Button variant="primary" onClick={() => setEditing("new")}>
            {t("projects:new")}
          </Button>
        }
      />
      <div className="mb-3 flex flex-wrap gap-2">
        <Input
          aria-label={t("projects:filters.search")}
          placeholder={t("projects:filters.search")}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="max-w-xs"
        />
        <Select
          aria-label={t("projects:fields.status")}
          value={status}
          onChange={(e) => setStatus(e.target.value as ProjectStatus | "")}
          className="max-w-[12rem]"
        >
          <option value="">{t("projects:filters.allStatuses")}</option>
          {PROJECT_STATUSES.map((s) => (
            <option key={s} value={s}>
              {t(`enums:projectStatus.${s}`)}
            </option>
          ))}
        </Select>
      </div>
      {(archive.error || remove.error) && (
        <div className="mb-3">
          <Alert>{errorText(archive.error ?? remove.error)}</Alert>
        </div>
      )}
      {loading ? (
        <Loading />
      ) : (
        <DataTable
          columns={columns}
          rows={shown}
          rowKey={(p) => p.id}
          caption={t("projects:title")}
          empty={
            <div>
              <p>{t("projects:empty")}</p>
              <p className="text-xs">{t("projects:emptyHint")}</p>
            </div>
          }
        />
      )}
      {editing && (
        <ProjectForm
          project={editing === "new" ? undefined : editing}
          onClose={() => setEditing(null)}
          onSaved={(saved) => {
            if (editing === "new") setProjectId(saved.id);
          }}
        />
      )}
      {deleting && (
        <ConfirmDialog
          title={t("common:confirm.deleteTitle", { name: deleting.name })}
          busy={remove.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() => remove.mutate(deleting)}
        />
      )}
    </section>
  );
}
