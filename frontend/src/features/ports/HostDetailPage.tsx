import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";

import { HelpButton } from "../../components/help/HelpButton";
import { NotesPanel } from "../../components/NotesPanel";
import { RequireProject } from "../../components/RequireProject";
import { Alert } from "../../components/ui/Alert";
import { Badge, EnumBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { DataTable } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { ConfirmDialog } from "../../components/ui/Modal";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { invalidateProjectData } from "../../lib/hooks";
import type { Host, Port, Project } from "../../lib/types";
import { CredentialsPanel } from "../credentials/CredentialsPanel";
import { HostForm } from "../hosts/HostForm";
import { JournalPanel } from "../journal/JournalPanel";
import { PortForm } from "./PortForm";
import { PortHistory } from "./PortHistory";
import { portColumns } from "./PortsTable";
import { canEditProject } from "../../lib/permissions";

function HostDetail({ project, hostId }: { project: Project; hostId: string }) {
  const { t } = useTranslation(["hosts", "ports", "common", "enums"]);
  const errorText = useErrorText();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const canEdit = canEditProject(project);

  const [editingHost, setEditingHost] = useState(false);
  const [deletingHost, setDeletingHost] = useState(false);
  const [portForm, setPortForm] = useState<Port | "new" | null>(null);
  const [historyOf, setHistoryOf] = useState<Port | null>(null);
  const [deletingPort, setDeletingPort] = useState<Port | null>(null);

  const host = useQuery({
    queryKey: ["host", project.id, hostId],
    queryFn: () => api<Host>(`/projects/${project.id}/hosts/${hostId}`),
  });
  const ports = useQuery({
    queryKey: ["host-ports", project.id, hostId],
    queryFn: () => api<Port[]>(`/projects/${project.id}/hosts/${hostId}/ports`),
  });

  const reobserve = useMutation({
    mutationFn: (p: Port) => send<Port>("PATCH", `/projects/${project.id}/ports/${p.id}`, {}),
    onSuccess: () => invalidateProjectData(qc, project.id),
  });
  const removePort = useMutation({
    mutationFn: (p: Port) => send("DELETE", `/projects/${project.id}/ports/${p.id}`),
    onSuccess: async () => {
      setDeletingPort(null);
      await invalidateProjectData(qc, project.id);
    },
  });
  const removeHost = useMutation({
    mutationFn: () => send("DELETE", `/projects/${project.id}/hosts/${hostId}`),
    onSuccess: async () => {
      await invalidateProjectData(qc, project.id);
      navigate("/hosts");
    },
  });

  if (host.isPending) return <Loading />;
  if (host.isError) {
    return (
      <div className="space-y-3">
        <QueryError error={host.error} />
        <Link to="/hosts" className="text-accent underline">
          {t("hosts:detail.back")}
        </Link>
      </div>
    );
  }
  const h = host.data;

  const columns: Column<Port>[] = [
    ...portColumns(t as unknown as (key: string) => string),
    {
      key: "actions",
      header: "",
      className: "text-right",
      cell: (p) => (
        <div className="flex flex-wrap items-center justify-end gap-1">
          <HelpButton
            subject={`${p.number}/${p.protocol}`}
            target={{
              kind: "context",
              subject: p.service?.name ?? `${p.number}/${p.protocol}`,
              info: { service: p.service?.name, port: p.number, product: p.service?.product, os: h.os_name },
            }}
          />
          <Button small onClick={() => navigate(`/ports/${p.id}`)}>
            {t("common:actions.details")}
          </Button>
          <Button small onClick={() => setHistoryOf(p)}>
            {t("common:actions.history")}
          </Button>
          {canEdit && (
            <>
              <Button small disabled={reobserve.isPending} onClick={() => reobserve.mutate(p)}>
                {t("ports:reobserve")}
              </Button>
              <Button small onClick={() => setPortForm(p)}>
                {t("common:actions.edit")}
              </Button>
              <Button small variant="danger" onClick={() => setDeletingPort(p)}>
                {t("common:actions.delete")}
              </Button>
            </>
          )}
        </div>
      ),
    },
  ];

  return (
    <>
      <Link to="/hosts" className="mb-2 inline-block text-xs text-accent underline">
        ← {t("hosts:detail.back")}
      </Link>
      <PageHeader
        title={h.name}
        actions={
          <>
            <HelpButton subject={h.name} target={{ kind: "context", subject: h.name, info: { os: h.os_name } }} />
            {canEdit && (
              <>
                <Button onClick={() => setEditingHost(true)}>{t("common:actions.edit")}</Button>
                <Button variant="danger" onClick={() => setDeletingHost(true)}>
                  {t("common:actions.delete")}
                </Button>
              </>
            )}
          </>
        }
      />
      {(reobserve.error || removePort.error || removeHost.error) && (
        <div className="mb-3">
          <Alert>{errorText(reobserve.error ?? removePort.error ?? removeHost.error)}</Alert>
        </div>
      )}

      <section aria-label={t("hosts:detail.info")} className="mb-6 grid gap-3 rounded-lg border border-border bg-surface p-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
        <Info label={t("hosts:hosts.fields.ip")} value={h.ip_address} mono />
        <Info label={t("hosts:hosts.fields.hostname")} value={h.hostname} mono />
        <Info label={t("hosts:hosts.fields.status")} value={<EnumBadge kind="hostStatus" value={h.status} />} />
        <Info label={t("hosts:hosts.fields.os")} value={[h.os_name, h.os_version].filter(Boolean).join(" ") || null} />
        <Info label={t("hosts:hosts.fields.firstSeen")} value={formatDateTime(h.first_seen_at)} />
        <Info label={t("hosts:hosts.fields.lastSeen")} value={formatDateTime(h.last_seen_at)} />
        <Info
          label={t("hosts:hosts.fields.tags")}
          value={h.tags.length ? <span className="flex flex-wrap gap-1">{h.tags.map((x) => <Badge key={x}>{x}</Badge>)}</span> : null}
        />
        <Info
          label={t("hosts:hosts.fields.parent")}
          value={
            h.parent_host_id ? (
              <Link className="text-accent underline" to={`/hosts/${h.parent_host_id}`}>
                {t("common:actions.details")}
              </Link>
            ) : null
          }
        />
      </section>

      <PageHeader
        title={t("ports:title")}
        actions={
          canEdit && (
            <Button variant="primary" onClick={() => setPortForm("new")}>
              {t("ports:new")}
            </Button>
          )
        }
      />
      {ports.isPending ? (
        <Loading />
      ) : ports.isError ? (
        <QueryError error={ports.error} onRetry={() => void ports.refetch()} />
      ) : (
        <DataTable columns={columns} rows={ports.data} rowKey={(p) => p.id} caption={t("ports:title")} empty={t("ports:emptyHost")} />
      )}

      <div className="mt-8 space-y-8">
        <JournalPanel projectId={project.id} filter={{ host_id: hostId }} canWrite={canEdit} />
        <CredentialsPanel projectId={project.id} filter={{ host_id: hostId }} defaults={{ host_id: hostId }} canWrite={canEdit} />
        <NotesPanel projectId={project.id} target={{ host_id: hostId }} canWrite={canEdit} />
      </div>

      {editingHost && <HostForm projectId={project.id} host={h} onClose={() => setEditingHost(false)} />}
      {portForm && (
        <PortForm
          projectId={project.id}
          hostId={hostId}
          port={portForm === "new" ? undefined : portForm}
          onClose={() => setPortForm(null)}
        />
      )}
      {historyOf && (
        <PortHistory
          projectId={project.id}
          portId={historyOf.id}
          label={`${historyOf.number}/${historyOf.protocol}`}
          onClose={() => setHistoryOf(null)}
        />
      )}
      {deletingPort && (
        <ConfirmDialog
          title={t("common:confirm.deleteTitle", { name: `${deletingPort.number}/${deletingPort.protocol}` })}
          busy={removePort.isPending}
          onCancel={() => setDeletingPort(null)}
          onConfirm={() => removePort.mutate(deletingPort)}
        />
      )}
      {deletingHost && (
        <ConfirmDialog
          title={t("common:confirm.deleteTitle", { name: h.name })}
          busy={removeHost.isPending}
          onCancel={() => setDeletingHost(false)}
          onConfirm={() => removeHost.mutate()}
        />
      )}
    </>
  );
}

function Info({ label, value, mono }: { label: string; value: React.ReactNode; mono?: boolean }) {
  return (
    <div>
      <div className="text-xs text-muted">{label}</div>
      <div className={mono ? "font-mono" : undefined}>{value || <span className="text-muted">—</span>}</div>
    </div>
  );
}

export function HostDetailPage() {
  const { hostId } = useParams();
  return <RequireProject>{(project) => <HostDetail project={project} hostId={hostId ?? ""} />}</RequireProject>;
}
