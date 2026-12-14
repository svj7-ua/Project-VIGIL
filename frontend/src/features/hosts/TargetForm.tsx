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
import { TARGET_TYPES } from "../../lib/types";
import type { Target } from "../../lib/types";

const schema = z.object({
  type: z.enum(["ipv4", "ipv6", "domain", "hostname", "cidr", "url"]),
  value: z.string().trim().min(1, "required").max(2048, "invalid"),
  label: z.string().trim().max(200, "invalid"),
  in_scope: z.boolean(),
  description: z.string().max(10000, "invalid"),
});
type Values = z.infer<typeof schema>;

interface Props {
  projectId: string;
  target?: Target;
  onClose: () => void;
}

export function TargetForm({ projectId, target, onClose }: Props) {
  const { t } = useTranslation(["hosts", "common", "enums"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      type: target?.type ?? "ipv4",
      value: target?.value ?? "",
      label: target?.label ?? "",
      in_scope: target?.in_scope ?? true,
      description: target?.description ?? "",
    },
  });
  const type = watch("type");

  const save = useMutation({
    mutationFn: (v: Values) => {
      const body = { ...v, label: v.label || null };
      return target
        ? send<Target>("PATCH", `/projects/${projectId}/targets/${target.id}`, body)
        : send<Target>("POST", `/projects/${projectId}/targets`, body);
    },
    onSuccess: async () => {
      await invalidateProjectData(qc, projectId);
      onClose();
    },
  });

  return (
    <Modal title={target ? t("hosts:scope.edit") : t("hosts:scope.new")} onClose={onClose}>
      <form className="space-y-3" noValidate onSubmit={handleSubmit((v) => save.mutate(v))}>
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        <div className="grid gap-3 sm:grid-cols-[10rem_1fr]">
          <Field label={t("hosts:scope.fields.type")} htmlFor="t-type">
            <Select id="t-type" {...register("type")}>
              {TARGET_TYPES.map((x) => (
                <option key={x} value={x}>
                  {t(`enums:targetType.${x}`)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t("hosts:scope.fields.value")} htmlFor="t-value" error={errors.value?.message}>
            <Input id="t-value" placeholder={t(`hosts:scope.valueHint.${type}`)} {...register("value")} />
          </Field>
        </div>
        <Field label={t("hosts:scope.fields.label")} htmlFor="t-label" error={errors.label?.message}>
          <Input id="t-label" {...register("label")} />
        </Field>
        <Checkbox id="t-scope" label={t("hosts:scope.fields.inScope")} {...register("in_scope")} />
        <Field label={t("hosts:scope.fields.description")} htmlFor="t-desc" error={errors.description?.message}>
          <Textarea id="t-desc" {...register("description")} />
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
