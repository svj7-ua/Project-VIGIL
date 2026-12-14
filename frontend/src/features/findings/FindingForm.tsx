import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { HostPortSelect } from "../../components/HostPortSelect";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Field, Input, Select, Textarea } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { api, send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import { FINDING_STATUSES, SEVERITIES } from "../../lib/types";
import type { Finding, Page, Vulnerability } from "../../lib/types";

const schema = z.object({
  title: z.string().trim().min(1, "required").max(300, "invalid"),
  description: z.string().max(50000, "invalid"),
  technical_details: z.string().max(50000, "invalid"),
  impact: z.string().max(50000, "invalid"),
  severity: z.enum(["critical", "high", "medium", "low", "info"]),
  status: z.enum(["draft", "open", "confirmed", "accepted_risk", "remediated", "false_positive"]),
  reproduction_steps: z.string().max(50000, "invalid"),
  remediation: z.string().max(50000, "invalid"),
  references: z.string().max(100000, "invalid"),
});
type Values = z.infer<typeof schema>;
interface AssetRow {
  key: number;
  hostId: string;
  portId: string;
}

interface Props {
  projectId: string;
  finding?: Finding;
  onClose: () => void;
  onSaved?: (f: Finding) => void;
}

export function FindingForm({ projectId, finding: f, onClose, onSaved }: Props) {
  const { t } = useTranslation(["findings", "common", "enums", "vulnerabilities"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const [rows, setRows] = useState<AssetRow[]>(
    (f?.assets ?? []).map((a, i) => ({ key: i, hostId: a.host_id, portId: a.port_id ?? "" })),
  );
  const [nextKey, setNextKey] = useState(rows.length);
  const [vulnIds, setVulnIds] = useState<string[]>((f?.vulnerabilities ?? []).map((v) => v.id));
  const [pick, setPick] = useState("");
  const [rowError, setRowError] = useState(false);

  const vulns = useQuery({
    queryKey: ["vulnerabilities", projectId, "options"],
    queryFn: () => api<Page<Vulnerability>>(`/projects/${projectId}/vulnerabilities?limit=200`),
  });
  const vulnById = new Map((vulns.data?.items ?? []).map((v) => [v.id, v]));
  // Linked vulnerabilities that are not in the first 200 still show their title.
  for (const v of f?.vulnerabilities ?? []) if (!vulnById.has(v.id)) vulnById.set(v.id, v as unknown as Vulnerability);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      title: f?.title ?? "",
      description: f?.description ?? "",
      technical_details: f?.technical_details ?? "",
      impact: f?.impact ?? "",
      severity: f?.severity ?? "medium",
      status: f?.status ?? "draft",
      reproduction_steps: f?.reproduction_steps ?? "",
      remediation: f?.remediation ?? "",
      references: f?.references.join("\n") ?? "",
    },
  });

  const save = useMutation({
    mutationFn: (v: Values) => {
      const body = {
        ...v,
        references: v.references.split("\n").map((x) => x.trim()).filter(Boolean),
        assets: rows.map((r) => ({ host_id: r.hostId, port_id: r.portId || null })),
        vulnerability_ids: vulnIds,
      };
      return f
        ? send<Finding>("PATCH", `/projects/${projectId}/findings/${f.id}`, body)
        : send<Finding>("POST", `/projects/${projectId}/findings`, body);
    },
    onSuccess: async (saved) => {
      await invalidateProjectData(qc, projectId);
      onSaved?.(saved);
      onClose();
    },
  });

  const text = (name: keyof Values, label: string, rowsCount = 3) => (
    <Field label={label} htmlFor={`f-${name}`} error={errors[name]?.message}>
      <Textarea id={`f-${name}`} rows={rowsCount} {...register(name)} />
    </Field>
  );

  return (
    <Modal title={f ? t("findings:edit") : t("findings:new")} onClose={onClose} wide>
      <form
        className="space-y-3"
        noValidate
        onSubmit={handleSubmit((v) => {
          if (rows.some((r) => !r.hostId)) {
            setRowError(true);
            return;
          }
          setRowError(false);
          save.mutate(v);
        })}
      >
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        <Field label={t("findings:fields.title")} htmlFor="f-title" error={errors.title?.message}>
          <Input id="f-title" {...register("title")} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("findings:fields.severity")} htmlFor="f-sev">
            <Select id="f-sev" {...register("severity")}>
              {SEVERITIES.map((s) => (
                <option key={s} value={s}>{t(`enums:severity.${s}`)}</option>
              ))}
            </Select>
          </Field>
          <Field label={t("findings:fields.status")} htmlFor="f-status">
            <Select id="f-status" {...register("status")}>
              {FINDING_STATUSES.map((s) => (
                <option key={s} value={s}>{t(`enums:findingStatus.${s}`)}</option>
              ))}
            </Select>
          </Field>
        </div>
        {text("description", t("findings:fields.description"))}
        {text("impact", t("findings:fields.impact"))}
        {text("technical_details", t("findings:fields.technicalDetails"))}
        {text("reproduction_steps", t("findings:fields.reproductionSteps"))}
        {text("remediation", t("findings:fields.remediation"))}

        <fieldset className="space-y-2 rounded border border-border p-3">
          <legend className="px-1 text-xs font-medium text-muted">{t("findings:fields.assets")}</legend>
          {rows.length === 0 && <p className="text-sm text-muted">{t("findings:assets.none")}</p>}
          {rows.map((r, i) => (
            <div key={r.key} className="flex items-end gap-2">
              <div className="flex-1">
                <HostPortSelect
                  projectId={projectId}
                  idPrefix={`asset-${r.key}`}
                  hostId={r.hostId}
                  portId={r.portId}
                  hostLabel={t("findings:assets.host")}
                  portLabel={t("findings:assets.port")}
                  wholeHostLabel={t("findings:assets.wholeHost")}
                  onChange={({ hostId, portId }) =>
                    setRows(rows.map((x, j) => (j === i ? { ...x, hostId, portId } : x)))
                  }
                />
              </div>
              <Button small variant="danger" onClick={() => setRows(rows.filter((_, j) => j !== i))}>
                {t("findings:assets.remove")}
              </Button>
            </div>
          ))}
          {rowError && <p role="alert" className="text-xs text-sev-critical">{t("validation:required")}</p>}
          <Button
            small
            onClick={() => {
              setRows([...rows, { key: nextKey, hostId: "", portId: "" }]);
              setNextKey(nextKey + 1);
            }}
          >
            {t("findings:assets.add")}
          </Button>
        </fieldset>

        <fieldset className="space-y-2 rounded border border-border p-3">
          <legend className="px-1 text-xs font-medium text-muted">{t("findings:fields.vulnerabilities")}</legend>
          {vulnIds.length === 0 && <p className="text-sm text-muted">{t("findings:vulns.none")}</p>}
          <ul className="space-y-1 text-sm">
            {vulnIds.map((id) => (
              <li key={id} className="flex items-center justify-between gap-2">
                <span>{vulnById.get(id)?.title ?? id}</span>
                <Button small variant="ghost" onClick={() => setVulnIds(vulnIds.filter((x) => x !== id))}>
                  {t("findings:assets.remove")}
                </Button>
              </li>
            ))}
          </ul>
          <div className="flex gap-2">
            <Select aria-label={t("findings:vulns.add")} value={pick} onChange={(e) => setPick(e.target.value)}>
              <option value="">{t("findings:vulns.choose")}</option>
              {(vulns.data?.items ?? [])
                .filter((v) => !vulnIds.includes(v.id))
                .map((v) => (
                  <option key={v.id} value={v.id}>
                    [{t(`enums:severity.${v.severity}`)}] {v.title}
                  </option>
                ))}
            </Select>
            <Button
              disabled={!pick}
              onClick={() => {
                setVulnIds([...vulnIds, pick]);
                setPick("");
              }}
            >
              {t("findings:vulns.add")}
            </Button>
          </div>
        </fieldset>

        <Field
          label={t("findings:fields.references")}
          htmlFor="f-references"
          hint={t("findings:fields.referencesHint")}
          error={errors.references?.message}
        >
          <Textarea id="f-references" rows={2} className="font-mono text-xs" {...register("references")} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("common:actions.cancel")}</Button>
          <Button type="submit" variant="primary" disabled={save.isPending}>
            {t("common:actions.save")}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
