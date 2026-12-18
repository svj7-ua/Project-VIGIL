import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useFieldArray, useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Field, Input, Select, Textarea } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { TOOLS } from "../../knowledge";
import { send } from "../../lib/api";
import { parseTags } from "../../lib/datetime";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import { extractPlaceholders } from "../../lib/placeholders";
import { JOURNAL_CATEGORIES } from "../../lib/types";
import type { SavedCommand } from "../../lib/types";

const schema = z.object({
  name: z.string().trim().min(1, "required").max(200, "invalid"),
  description: z.string().max(20000, "invalid"),
  tool: z.string().trim().max(128, "invalid"),
  category: z.string(),
  syntax: z.string().trim().min(1, "required").max(20000, "invalid"),
  parameters: z
    .array(
      z.object({
        name: z.string().trim().min(1, "required").max(64, "invalid"),
        description: z.string().max(300, "invalid"),
        default: z.string().max(200, "invalid"),
      }),
    )
    .max(30, "invalid"),
  expected_output: z.string().max(20000, "invalid"),
  tags: z.string().max(1000, "invalid").refine((v) => v.split(",").every((x) => x.trim().length <= 40), "invalid"),
});
type Values = z.infer<typeof schema>;

interface Props {
  projectId: string;
  command?: SavedCommand;
  onClose: () => void;
}

export function CommandForm({ projectId, command: c, onClose }: Props) {
  const { t } = useTranslation(["commands", "common", "journal"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const {
    register,
    control,
    handleSubmit,
    getValues,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: c?.name ?? "",
      description: c?.description ?? "",
      tool: c?.tool ?? "",
      category: c?.category ?? "",
      syntax: c?.syntax ?? "",
      parameters: c?.parameters.map((p) => ({ name: p.name, description: p.description ?? "", default: p.default ?? "" })) ?? [],
      expected_output: c?.expected_output ?? "",
      tags: c?.tags.join(", ") ?? "",
    },
  });
  const { fields, append, remove } = useFieldArray({ control, name: "parameters" });

  const detect = () => {
    const have = new Set(getValues("parameters").map((p) => p.name));
    for (const name of extractPlaceholders(getValues("syntax"))) {
      if (!have.has(name)) append({ name, description: "", default: "" });
    }
  };

  const save = useMutation({
    mutationFn: (f: Values) => {
      const body = {
        name: f.name,
        description: f.description,
        tool: f.tool || null,
        category: f.category || null,
        syntax: f.syntax,
        parameters: f.parameters,
        expected_output: f.expected_output,
        tags: parseTags(f.tags),
      };
      return c
        ? send<SavedCommand>("PATCH", `/projects/${projectId}/commands/${c.id}`, body)
        : send<SavedCommand>("POST", `/projects/${projectId}/commands`, body);
    },
    onSuccess: async () => {
      await invalidateProjectData(qc, projectId);
      onClose();
    },
  });

  return (
    <Modal title={c ? t("commands:edit") : t("commands:new")} onClose={onClose} wide>
      <form className="space-y-3" noValidate onSubmit={handleSubmit((f) => save.mutate(f))}>
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        <p className="text-xs text-muted">{t("commands:notExecuted")}</p>
        <Field label={t("commands:fields.name")} htmlFor="c-name" error={errors.name?.message}>
          <Input id="c-name" {...register("name")} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("commands:fields.tool")} htmlFor="c-tool" error={errors.tool?.message}>
            <Input id="c-tool" list="c-tools" autoComplete="off" {...register("tool")} />
            <datalist id="c-tools">
              {TOOLS.map((x) => (
                <option key={x.id} value={x.name} />
              ))}
            </datalist>
          </Field>
          <Field label={t("commands:fields.category")} htmlFor="c-cat">
            <Select id="c-cat" {...register("category")}>
              <option value="">{t("commands:fields.noCategory")}</option>
              {JOURNAL_CATEGORIES.map((x) => (
                <option key={x} value={x}>
                  {t(`journal:category.${x}`)}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field label={t("commands:fields.description")} htmlFor="c-desc" error={errors.description?.message}>
          <Textarea id="c-desc" rows={2} {...register("description")} />
        </Field>
        <Field label={t("commands:fields.syntax")} htmlFor="c-syntax" hint={t("commands:fields.syntaxHint")} error={errors.syntax?.message}>
          <Textarea id="c-syntax" rows={3} className="font-mono text-xs" spellCheck={false} {...register("syntax")} />
        </Field>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <span className="text-xs font-medium text-muted">{t("commands:fields.parameters")}</span>
            <span className="flex gap-1">
              <Button small onClick={detect}>
                {t("commands:fields.detectParams")}
              </Button>
              <Button small onClick={() => append({ name: "", description: "", default: "" })}>
                {t("commands:fields.addParam")}
              </Button>
            </span>
          </div>
          <ul className="space-y-2">
            {fields.map((field, i) => (
              <li key={field.id} className="grid gap-2 sm:grid-cols-[10rem_1fr_10rem_auto]">
                <Input aria-label={t("commands:fields.paramName")} placeholder={t("commands:fields.paramName")} className="font-mono text-xs" {...register(`parameters.${i}.name`)} />
                <Input aria-label={t("commands:fields.paramDescription")} placeholder={t("commands:fields.paramDescription")} {...register(`parameters.${i}.description`)} />
                <Input aria-label={t("commands:fields.paramDefault")} placeholder={t("commands:fields.paramDefault")} className="font-mono text-xs" {...register(`parameters.${i}.default`)} />
                <Button small variant="ghost" aria-label={t("commands:fields.removeParam")} onClick={() => remove(i)}>
                  ✕
                </Button>
                {errors.parameters?.[i]?.name && (
                  <p role="alert" className="text-xs text-sev-critical sm:col-span-4">
                    {t("validation:required")}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </div>

        <Field label={t("commands:fields.expectedOutput")} htmlFor="c-exp" error={errors.expected_output?.message}>
          <Textarea id="c-exp" rows={2} {...register("expected_output")} />
        </Field>
        <Field label={t("commands:fields.tags")} htmlFor="c-tags" hint={t("commands:fields.tagsHint")} error={errors.tags?.message}>
          <Input id="c-tags" {...register("tags")} />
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
