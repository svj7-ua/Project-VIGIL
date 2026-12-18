import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Controller, useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { HostPortSelect } from "../../components/HostPortSelect";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Checkbox, Field, Input, Select, Textarea } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import { CREDENTIAL_KINDS } from "../../lib/types";
import type { Credential } from "../../lib/types";

const schema = z
  .object({
    username: z.string().trim().max(255, "invalid"),
    secret: z.string().max(20000, "invalid"),
    kind: z.enum(CREDENTIAL_KINDS),
    hash_type: z.string().trim().max(64, "invalid"),
    source: z.string().trim().max(300, "invalid"),
    notes: z.string().max(20000, "invalid"),
    validated: z.boolean(),
    host_id: z.string(),
    port_id: z.string(),
  })
  .refine((v) => v.username.length > 0 || v.secret.length > 0, { path: ["username"], message: "required" });
type Values = z.infer<typeof schema>;

export interface CredentialDefaults {
  host_id?: string;
  port_id?: string;
}

interface Props {
  projectId: string;
  credential?: Credential;
  defaults?: CredentialDefaults;
  onClose: () => void;
}

export function CredentialForm({ projectId, credential: c, defaults = {}, onClose }: Props) {
  const { t } = useTranslation(["credentials", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const {
    register,
    control,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      username: c?.username ?? "",
      secret: c?.secret ?? "",
      kind: (c?.kind as Values["kind"]) ?? "password",
      hash_type: c?.hash_type ?? "",
      source: c?.source ?? "",
      notes: c?.notes ?? "",
      validated: c?.validated ?? false,
      host_id: c?.host_id ?? defaults.host_id ?? "",
      port_id: c?.port_id ?? defaults.port_id ?? "",
    },
  });

  const save = useMutation({
    mutationFn: (f: Values) => {
      const body = {
        username: f.username,
        secret: f.secret,
        kind: f.kind,
        hash_type: f.hash_type || null,
        source: f.source,
        notes: f.notes,
        validated: f.validated,
        host_id: f.host_id || null,
        port_id: f.port_id || null,
      };
      return c
        ? send<Credential>("PATCH", `/projects/${projectId}/credentials/${c.id}`, body)
        : send<Credential>("POST", `/projects/${projectId}/credentials`, body);
    },
    onSuccess: async () => {
      await invalidateProjectData(qc, projectId);
      onClose();
    },
  });

  return (
    <Modal title={c ? t("credentials:edit") : t("credentials:new")} onClose={onClose} wide>
      <form className="space-y-3" noValidate onSubmit={handleSubmit((f) => save.mutate(f))}>
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        <p className="text-xs text-muted">{t("credentials:plaintextNotice")}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("credentials:fields.username")} htmlFor="cr-user" error={errors.username?.message}>
            <Input id="cr-user" autoComplete="off" {...register("username")} />
          </Field>
          <Field label={t("credentials:fields.kind")} htmlFor="cr-kind">
            <Select id="cr-kind" {...register("kind")}>
              {CREDENTIAL_KINDS.map((k) => (
                <option key={k} value={k}>
                  {t(`credentials:kind.${k}`)}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field label={t("credentials:fields.secret")} htmlFor="cr-secret" error={errors.secret?.message}>
          <Textarea id="cr-secret" rows={2} autoComplete="off" spellCheck={false} className="font-mono text-xs" {...register("secret")} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("credentials:fields.hashType")} htmlFor="cr-hash" hint={t("credentials:fields.hashTypeHint")} error={errors.hash_type?.message}>
            <Input id="cr-hash" {...register("hash_type")} />
          </Field>
          <Field label={t("credentials:fields.source")} htmlFor="cr-source" error={errors.source?.message}>
            <Input id="cr-source" {...register("source")} />
          </Field>
        </div>
        <Controller
          control={control}
          name="host_id"
          render={({ field: host }) => (
            <Controller
              control={control}
              name="port_id"
              render={({ field: port }) => (
                <HostPortSelect
                  projectId={projectId}
                  idPrefix="cr"
                  hostId={host.value}
                  portId={port.value}
                  hostLabel={t("credentials:fields.host")}
                  portLabel={t("credentials:fields.port")}
                  wholeHostLabel={t("credentials:fields.wholeHost")}
                  onChange={({ hostId, portId }) => {
                    host.onChange(hostId);
                    port.onChange(portId);
                  }}
                />
              )}
            />
          )}
        />
        <Field label={t("credentials:fields.notes")} htmlFor="cr-notes" error={errors.notes?.message}>
          <Textarea id="cr-notes" rows={2} {...register("notes")} />
        </Field>
        <Checkbox id="cr-validated" label={t("credentials:fields.validated")} {...register("validated")} />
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
