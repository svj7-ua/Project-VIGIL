import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Checkbox, Field, Input, Select, Textarea } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import { PORT_PROTOCOLS, PORT_STATES } from "../../lib/types";
import type { Port } from "../../lib/types";

const isPort = (v: string) => /^\d+$/.test(v) && Number(v) >= 1 && Number(v) <= 65535;

const CVE_RE = /^CVE-\d{4}-\d{4,}$/i;
/** CVE ids separated by spaces, commas or new lines. */
const splitCves = (text: string): string[] => text.split(/[\s,;]+/).filter(Boolean);

const schema = z.object({
  number: z.string().refine(isPort, "port"),
  protocol: z.enum(["tcp", "udp"]),
  state: z.enum(["open", "closed", "filtered", "unknown"]),
  service_name: z.string().trim().max(128, "invalid"),
  product: z.string().trim().max(128, "invalid"),
  version: z.string().trim().max(128, "invalid"),
  banner: z.string().max(10000, "invalid"),
  extra_info: z.string().max(10000, "invalid"),
  config_observations: z.string().max(10000, "invalid"),
  references: z.string().max(100000, "invalid"),
  cves: z
    .string()
    .max(10000, "invalid")
    .refine((v) => splitCves(v).every((c) => CVE_RE.test(c)), "invalid"),
  is_outdated: z.boolean(),
  is_misconfigured: z.boolean(),
});
type Values = z.infer<typeof schema>;

interface Props {
  projectId: string;
  hostId: string;
  port?: Port;
  onClose: () => void;
}

export function PortForm({ projectId, hostId, port, onClose }: Props) {
  const { t } = useTranslation(["ports", "common", "enums"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const svc = port?.service;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      number: port ? String(port.number) : "",
      protocol: port?.protocol ?? "tcp",
      state: port?.state ?? "open",
      service_name: svc?.name ?? "",
      product: svc?.product ?? "",
      version: svc?.version ?? "",
      banner: svc?.banner ?? "",
      extra_info: svc?.extra_info ?? "",
      config_observations: svc?.config_observations ?? "",
      references: svc?.references.join("\n") ?? "",
      cves: svc?.cves.join("\n") ?? "",
      is_outdated: svc?.is_outdated ?? false,
      is_misconfigured: svc?.is_misconfigured ?? false,
    },
  });

  const save = useMutation({
    mutationFn: (v: Values) => {
      const service = v.service_name
        ? {
            name: v.service_name,
            product: v.product || null,
            version: v.version || null,
            banner: v.banner || null,
            extra_info: v.extra_info,
            config_observations: v.config_observations,
            references: v.references.split("\n").map((x) => x.trim()).filter(Boolean),
            cves: splitCves(v.cves),
            is_outdated: v.is_outdated,
            is_misconfigured: v.is_misconfigured,
          }
        : null;
      if (port) {
        // Without a service name an existing service is removed; otherwise it is left alone.
        return send<Port>("PATCH", `/projects/${projectId}/ports/${port.id}`, {
          state: v.state,
          ...(service || port.service ? { service } : {}),
        });
      }
      return send<Port>("POST", `/projects/${projectId}/hosts/${hostId}/ports`, {
        number: Number(v.number),
        protocol: v.protocol,
        state: v.state,
        ...(service ? { service } : {}),
      });
    },
    onSuccess: async () => {
      await invalidateProjectData(qc, projectId);
      onClose();
    },
  });

  return (
    <Modal title={port ? t("ports:edit") : t("ports:new")} onClose={onClose} wide>
      <form className="space-y-3" noValidate onSubmit={handleSubmit((v) => save.mutate(v))}>
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        {port && <p className="text-xs text-muted">{t("ports:history.by")}</p>}
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label={t("ports:fields.number")} htmlFor="po-number" error={errors.number?.message}>
            <Input
              id="po-number"
              inputMode="numeric"
              className="font-mono"
              disabled={!!port}
              {...register("number")}
            />
          </Field>
          <Field label={t("ports:fields.protocol")} htmlFor="po-proto">
            <Select id="po-proto" disabled={!!port} {...register("protocol")}>
              {PORT_PROTOCOLS.map((p) => (
                <option key={p} value={p}>
                  {t(`enums:protocol.${p}`)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t("ports:fields.state")} htmlFor="po-state">
            <Select id="po-state" {...register("state")}>
              {PORT_STATES.map((s) => (
                <option key={s} value={s}>
                  {t(`enums:portState.${s}`)}
                </option>
              ))}
            </Select>
          </Field>
        </div>

        <fieldset className="space-y-3 rounded border border-border p-3">
          <legend className="px-1 text-xs font-medium text-muted">{t("ports:service.section")}</legend>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label={t("ports:service.name")} htmlFor="sv-name" error={errors.service_name?.message}>
              <Input id="sv-name" {...register("service_name")} />
            </Field>
            <Field label={t("ports:service.product")} htmlFor="sv-product" error={errors.product?.message}>
              <Input id="sv-product" {...register("product")} />
            </Field>
            <Field label={t("ports:service.version")} htmlFor="sv-version" error={errors.version?.message}>
              <Input id="sv-version" {...register("version")} />
            </Field>
          </div>
          <Field label={t("ports:service.banner")} htmlFor="sv-banner" error={errors.banner?.message}>
            <Textarea id="sv-banner" rows={2} className="font-mono text-xs" {...register("banner")} />
          </Field>
          <Field label={t("ports:service.extra")} htmlFor="sv-extra" error={errors.extra_info?.message}>
            <Textarea id="sv-extra" rows={2} {...register("extra_info")} />
          </Field>
          <Field label={t("ports:service.config")} htmlFor="sv-config" error={errors.config_observations?.message}>
            <Textarea id="sv-config" rows={2} {...register("config_observations")} />
          </Field>
          <Field
            label={t("ports:service.references")}
            htmlFor="sv-refs"
            hint={t("ports:service.referencesHint")}
            error={errors.references?.message}
          >
            <Textarea id="sv-refs" rows={2} className="font-mono text-xs" {...register("references")} />
          </Field>
          <Field label={t("ports:service.cves")} htmlFor="sv-cves" hint={t("ports:service.cvesHint")} error={errors.cves?.message}>
            <Textarea id="sv-cves" rows={2} className="font-mono text-xs" placeholder="CVE-2011-2523" {...register("cves")} />
          </Field>
          <div className="flex flex-wrap gap-4">
            <Checkbox id="sv-outdated" label={t("ports:service.outdated")} {...register("is_outdated")} />
            <Checkbox id="sv-misconf" label={t("ports:service.misconfigured")} {...register("is_misconfigured")} />
          </div>
        </fieldset>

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
