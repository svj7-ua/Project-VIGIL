import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";

import { EvidencePanel } from "../../components/EvidencePanel";
import { Markdown } from "../../components/Markdown";
import { ReferenceList } from "../../components/ReferenceList";
import { NotesPanel } from "../../components/NotesPanel";
import { RequireProject } from "../../components/RequireProject";
import { Alert } from "../../components/ui/Alert";
import { EnumBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/Modal";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { invalidateProjectData } from "../../lib/hooks";
import type { Finding, Project } from "../../lib/types";
import { JournalPanel } from "../journal/JournalPanel";
import { FindingForm } from "./FindingForm";
import { canEditProject } from "../../lib/permissions";

function Section({ title, body }: { title: string; body: string }) {
  if (!body) return null;
  return (
    <section>
      <h2 className="mb-1 font-semibold">{title}</h2>
      <Markdown>{body}</Markdown>
    </section>
  );
}

function Detail({ project, id }: { project: Project; id: string }) {
  const { t } = useTranslation(["findings", "vulnerabilities", "common", "enums"]);
  const errorText = useErrorText();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const canEdit = canEditProject(project);
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const query = useQuery({
    queryKey: ["finding", project.id, id],
    queryFn: () => api<Finding>(`/projects/${project.id}/findings/${id}`),
  });
  const remove = useMutation({
    mutationFn: () => send("DELETE", `/projects/${project.id}/findings/${id}`),
    onSuccess: async () => {
      await invalidateProjectData(qc, project.id);
      navigate("/findings");
    },
  });

  if (query.isPending) return <Loading />;
  if (query.isError) {
    return (
      <div className="space-y-3">
        <QueryError error={query.error} />
        <Link to="/findings" className="text-accent underline">{t("findings:detail.back")}</Link>
      </div>
    );
  }
  const f = query.data;

  return (
    <>
      <Link to="/findings" className="mb-2 inline-block text-xs text-accent underline">
        ← {t("findings:detail.back")}
      </Link>
      <PageHeader
        title={f.title}
        actions={
          canEdit && (
            <>
              <Button onClick={() => setEditing(true)}>{t("common:actions.edit")}</Button>
              <Button variant="danger" onClick={() => setDeleting(true)}>{t("common:actions.delete")}</Button>
            </>
          )
        }
      />
      {remove.error && <div className="mb-3"><Alert>{errorText(remove.error)}</Alert></div>}

      <div className="mb-6 flex flex-wrap items-center gap-3 text-sm">
        <EnumBadge kind="severity" value={f.severity} />
        <EnumBadge kind="findingStatus" value={f.status} />
        <span className="text-xs text-muted">{t("common:labels.updated")}: {formatDateTime(f.updated_at)}</span>
      </div>

      <div className="space-y-6">
        <Section title={t("findings:fields.description")} body={f.description} />
        <Section title={t("findings:fields.impact")} body={f.impact} />
        <Section title={t("findings:fields.technicalDetails")} body={f.technical_details} />
        <Section title={t("findings:fields.reproductionSteps")} body={f.reproduction_steps} />
        <Section title={t("findings:fields.remediation")} body={f.remediation} />
        {f.references.length > 0 && (
          <section>
            <h2 className="mb-1 font-semibold">{t("findings:fields.references")}</h2>
            <ReferenceList items={f.references} />
          </section>
        )}

        <section>
          <h2 className="mb-1 font-semibold">{t("findings:fields.assets")}</h2>
          {f.assets.length === 0 ? (
            <p className="text-sm text-muted">{t("findings:assets.none")}</p>
          ) : (
            <ul className="space-y-1 text-sm">
              {f.assets.map((a) => (
                <li key={a.id}>
                  <Link className="font-mono text-xs text-accent underline" to={`/hosts/${a.host_id}`}>
                    {a.port_number ? `${a.host_name}:${a.port_number}/${a.port_protocol}` : a.host_name}
                  </Link>
                  {a.host_ip_address && <span className="ml-2 text-xs text-muted">{a.host_ip_address}</span>}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h2 className="mb-1 font-semibold">{t("findings:fields.vulnerabilities")}</h2>
          {f.vulnerabilities.length === 0 ? (
            <p className="text-sm text-muted">{t("findings:vulns.none")}</p>
          ) : (
            <ul className="space-y-1 text-sm">
              {f.vulnerabilities.map((v) => (
                <li key={v.id} className="flex items-center gap-2">
                  <EnumBadge kind="severity" value={v.severity} />
                  <Link className="text-accent underline" to={`/vulnerabilities/${v.id}`}>{v.title}</Link>
                  <EnumBadge kind="vulnerabilityStatus" value={v.status} />
                </li>
              ))}
            </ul>
          )}
        </section>

        <EvidencePanel projectId={project.id} parent={{ kind: "finding", id }} canEdit={canEdit} />
        <JournalPanel projectId={project.id} filter={{ finding_id: id }} defaults={{ finding_id: id }} canWrite={canEdit} />
        <NotesPanel projectId={project.id} target={{ finding_id: id }} canWrite={canEdit} />
      </div>

      {editing && <FindingForm projectId={project.id} finding={f} onClose={() => setEditing(false)} />}
      {deleting && (
        <ConfirmDialog
          title={t("common:confirm.deleteTitle", { name: f.title })}
          busy={remove.isPending}
          onCancel={() => setDeleting(false)}
          onConfirm={() => remove.mutate()}
        />
      )}
    </>
  );
}

export function FindingDetailPage() {
  const { id } = useParams();
  return <RequireProject>{(project) => <Detail project={project} id={id ?? ""} />}</RequireProject>;
}
