import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { useProjectHosts } from "../../components/HostPortSelect";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Field, Input, Select, Textarea } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { api, send } from "../../lib/api";
import { fromLocalInput, toLocalInput } from "../../lib/datetime";
import { useErrorText } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { invalidateProjectData } from "../../lib/hooks";
import { FLAG_KINDS } from "../../lib/types";
import type { CtfFlag, JournalEntry, Page } from "../../lib/types";

const schema = z
  .object({
    kind: z.enum(FLAG_KINDS),
    name: z.string().trim().max(120, "invalid"),
    value: z.string().trim().max(500, "invalid"),
    captured_at: z.string().min(1, "required").refine((v) => !Number.isNaN(new Date(v).getTime()), "invalid"),
    location: z.string().trim().max(500, "invalid"),
    method: z.string().max(20000, "invalid"),
    host_id: z.string(),
    journal_entry_id: z.string(),
  })
  .refine((v) => v.value || v.name, { path: ["value"], message: "required" });
type Values = z.infer<typeof schema>;

export interface FlagDefaults {
  journal_entry_id?: string;
  host_id?: string;
}

const DEFAULT_NAMES: Record<(typeof FLAG_KINDS)[number], string> = { user: "user.txt", root: "root.txt", other: "" };

export function FlagForm({
  projectId,
  flag,
  defaults = {},
  onClose,
}: {
  projectId: string;
  flag?: CtfFlag;
  defaults?: FlagDefaults;
  onClose: () => void;
}) {
  const { t } = useTranslation(["ctf", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const hosts = useProjectHosts(projectId);
  const entries = useQuery({
    queryKey: ["journal", projectId, "flag-options"],
    queryFn: () => api<Page<JournalEntry>>(`/projects/${projectId}/journal?limit=200&order=desc`),
  });
  const {
    register,
    handleSubmit,
    setValue,
    getValues,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      kind: (flag?.kind as Values["kind"]) ?? "user",
      name: flag?.name ?? (flag ? "" : DEFAULT_NAMES.user),
      value: flag?.value ?? "",
      captured_at: toLocalInput(flag?.captured_at ?? new Date()),
      location: flag?.location ?? "",
      method: flag?.method ?? "",
      host_id: flag?.host_id ?? defaults.host_id ?? "",
      journal_entry_id: flag?.journal_entry_id ?? defaults.journal_entry_id ?? "",
    },
  });

  const save = useMutation({
    mutationFn: (v: Values) => {
      const body = {
        ...v,
        captured_at: fromLocalInput(v.captured_at),
        host_id: v.host_id || null,
        journal_entry_id: v.journal_entry_id || null,
      };
      return flag
        ? send<CtfFlag>("PATCH", `/projects/${projectId}/flags/${flag.id}`, body)
        : send<CtfFlag>("POST", `/projects/${projectId}/flags`, body);
    },
    onSuccess: async () => {
      await invalidateProjectData(qc, projectId);
      onClose();
    },
  });

  const kindField = register("kind");

  return (
    <Modal title={flag ? t("ctf:flags.edit") : t("ctf:flags.new")} onClose={onClose} wide>
      <form className="space-y-3" noValidate onSubmit={handleSubmit((v) => save.mutate(v))}>
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label={t("ctf:flags.fields.kind")} htmlFor="f-kind">
            <Select
              id="f-kind"
              {...kindField}
              onChange={(e) => {
                void kindField.onChange(e);
                // Suggest the usual file name while the user has not typed their own.
                const name = getValues("name");
                if (!name || Object.values(DEFAULT_NAMES).includes(name)) {
                  setValue("name", DEFAULT_NAMES[e.target.value as Values["kind"]]);
                }
              }}
            >
              {FLAG_KINDS.map((k) => (
                <option key={k} value={k}>
                  {t(`ctf:flags.kind.${k}`)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t("ctf:flags.fields.name")} htmlFor="f-name" error={errors.name?.message}>
            <Input id="f-name" {...register("name")} />
          </Field>
          <Field label={t("ctf:flags.fields.capturedAt")} htmlFor="f-when" error={errors.captured_at?.message}>
            <Input id="f-when" type="datetime-local" {...register("captured_at")} />
          </Field>
        </div>
        <Field label={t("ctf:flags.fields.value")} htmlFor="f-value" error={errors.value?.message}>
          <Input id="f-value" className="font-mono" spellCheck={false} autoComplete="off" {...register("value")} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("ctf:flags.fields.location")} htmlFor="f-location" hint={t("ctf:flags.fields.locationHint")} error={errors.location?.message}>
            <Input id="f-location" className="font-mono" spellCheck={false} {...register("location")} />
          </Field>
          <Field label={t("ctf:flags.fields.host")} htmlFor="f-host">
            <Select id="f-host" {...register("host_id")}>
              <option value="">{t("ctf:flags.fields.none")}</option>
              {(hosts.data?.items ?? []).map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name}
                  {h.ip_address ? ` (${h.ip_address})` : ""}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field label={t("ctf:flags.fields.entry")} htmlFor="f-entry" hint={t("ctf:flags.fields.entryHint")}>
          <Select id="f-entry" {...register("journal_entry_id")}>
            <option value="">{t("ctf:flags.fields.none")}</option>
            {(entries.data?.items ?? []).map((e) => (
              <option key={e.id} value={e.id}>
                {formatDateTime(e.occurred_at)} — {e.title}
              </option>
            ))}
          </Select>
        </Field>
        <Field label={t("ctf:flags.fields.method")} htmlFor="f-method" hint={t("ctf:flags.fields.methodHint")} error={errors.method?.message}>
          <Textarea id="f-method" rows={4} {...register("method")} />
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
