import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Field, Input, Select } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { api, send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import { HOST_STATUSES } from "../../lib/types";
import type { Host, Page, Target } from "../../lib/types";

const schema = z
  .object({
    name: z.string().trim().min(1, "required").max(255, "invalid"),
    ip_address: z.string().trim().max(45, "invalid"),
    hostname: z.string().trim().max(255, "invalid"),
    os_name: z.string().trim().max(128, "invalid"),
    os_version: z.string().trim().max(128, "invalid"),
    status: z.enum(["up", "down", "unknown"]),
    target_id: z.string(),
    parent_host_id: z.string(),
    tags: z.string().max(1000, "invalid"),
  })
  .refine((v) => v.ip_address || v.hostname, { path: ["ip_address"], message: "addressRequired" });
type Values = z.infer<typeof schema>;

const splitTags = (text: string) =>
  text
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean);

interface Props {
  projectId: string;
  host?: Host;
  onClose: () => void;
  onSaved?: (host: Host) => void;
}

export function HostForm({ projectId, host, onClose, onSaved }: Props) {
  const { t } = useTranslation(["hosts", "common", "enums"]);
  const errorText = useErrorText();
  const qc = useQueryClient();

  // Options for the "target" and "parent" selects (a project rarely has more than a few hundred).
  const targets = useQuery({
    queryKey: ["targets", projectId, "options"],
    queryFn: () => api<Page<Target>>(`/projects/${projectId}/targets?limit=200`),
  });
  const hosts = useQuery({
    queryKey: ["hosts", projectId, "options"],
    queryFn: () => api<Page<Host>>(`/projects/${projectId}/hosts?limit=200`),
  });

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: host?.name ?? "",
      ip_address: host?.ip_address ?? "",
      hostname: host?.hostname ?? "",
      os_name: host?.os_name ?? "",
      os_version: host?.os_version ?? "",
      status: host?.status ?? "unknown",
      target_id: host?.target_id ?? "",
      parent_host_id: host?.parent_host_id ?? "",
      tags: host?.tags.join(", ") ?? "",
    },
  });

  const save = useMutation({
    mutationFn: (v: Values) => {
      const body = {
        name: v.name,
        ip_address: v.ip_address || null,
        hostname: v.hostname || null,
        os_name: v.os_name || null,
        os_version: v.os_version || null,
        status: v.status,
        target_id: v.target_id || null,
        parent_host_id: v.parent_host_id || null,
        tags: splitTags(v.tags),
      };
      return host
        ? send<Host>("PATCH", `/projects/${projectId}/hosts/${host.id}`, body)
        : send<Host>("POST", `/projects/${projectId}/hosts`, body);
    },
    onSuccess: async (saved) => {
      await invalidateProjectData(qc, projectId);
      onSaved?.(saved);
      onClose();
    },
  });

  const addressError =
    errors.ip_address?.message === "addressRequired" ? t("hosts:hosts.addressHint") : errors.ip_address?.message;
  const parents = (hosts.data?.items ?? []).filter((h) => h.id !== host?.id);

  return (
    <Modal title={host ? t("hosts:hosts.edit") : t("hosts:hosts.new")} onClose={onClose} wide>
      <form className="space-y-3" noValidate onSubmit={handleSubmit((v) => save.mutate(v))}>
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("hosts:hosts.fields.name")} htmlFor="h-name" error={errors.name?.message}>
            <Input id="h-name" {...register("name")} />
          </Field>
          <Field label={t("hosts:hosts.fields.status")} htmlFor="h-status">
            <Select id="h-status" {...register("status")}>
              {HOST_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`enums:hostStatus.${s}`)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t("hosts:hosts.fields.ip")} htmlFor="h-ip" error={addressError}>
            <Input id="h-ip" className="font-mono" {...register("ip_address")} />
          </Field>
          <Field label={t("hosts:hosts.fields.hostname")} htmlFor="h-hostname" error={errors.hostname?.message}>
            <Input id="h-hostname" className="font-mono" {...register("hostname")} />
          </Field>
          <Field label={t("hosts:hosts.fields.os")} htmlFor="h-os" error={errors.os_name?.message}>
            <Input id="h-os" {...register("os_name")} />
          </Field>
          <Field label={t("hosts:hosts.fields.osVersion")} htmlFor="h-osv" error={errors.os_version?.message}>
            <Input id="h-osv" {...register("os_version")} />
          </Field>
          <Field label={t("hosts:hosts.fields.target")} htmlFor="h-target">
            <Select id="h-target" {...register("target_id")}>
              <option value="">{t("hosts:hosts.noTarget")}</option>
              {(targets.data?.items ?? []).map((x) => (
                <option key={x.id} value={x.id}>
                  {x.value}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t("hosts:hosts.fields.parent")} htmlFor="h-parent">
            <Select id="h-parent" {...register("parent_host_id")}>
              <option value="">{t("hosts:hosts.noParent")}</option>
              {parents.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field
          label={t("hosts:hosts.fields.tags")}
          htmlFor="h-tags"
          hint={t("hosts:hosts.fields.tagsHint")}
          error={errors.tags?.message}
        >
          <Input id="h-tags" {...register("tags")} />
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
