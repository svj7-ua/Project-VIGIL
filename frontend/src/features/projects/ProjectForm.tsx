import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Field, Input, Select, Textarea } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { PROJECT_STATUSES } from "../../lib/types";
import type { Project } from "../../lib/types";
import { projectsQueryKey } from "./ActiveProject";

const schema = z
  .object({
    name: z.string().trim().min(1, "required").max(200, "invalid"),
    client: z.string().trim().max(200, "invalid"),
    description: z.string().max(10000, "invalid"),
    start_date: z.string().min(1, "required"),
    end_date: z.string(),
    status: z.enum(["planning", "active", "completed", "archived"]),
    general_notes: z.string().max(50000, "invalid"),
  })
  .refine((v) => !v.end_date || v.end_date >= v.start_date, {
    path: ["end_date"],
    message: "endBeforeStart",
  });
type Values = z.infer<typeof schema>;

const today = () => new Date().toISOString().slice(0, 10);

interface Props {
  project?: Project;
  onClose: () => void;
  onSaved?: (project: Project) => void;
}

export function ProjectForm({ project, onClose, onSaved }: Props) {
  const { t } = useTranslation(["projects", "common", "enums"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: project?.name ?? "",
      client: project?.client ?? "",
      description: project?.description ?? "",
      start_date: project?.start_date ?? today(),
      end_date: project?.end_date ?? "",
      status: project?.status ?? "planning",
      general_notes: project?.general_notes ?? "",
    },
  });

  const save = useMutation({
    mutationFn: (v: Values) => {
      const body = { ...v, client: v.client || null, end_date: v.end_date || null };
      return project
        ? send<Project>("PATCH", `/projects/${project.id}`, body)
        : send<Project>("POST", "/projects", body);
    },
    onSuccess: (saved) => {
      void qc.invalidateQueries({ queryKey: projectsQueryKey });
      onSaved?.(saved);
      onClose();
    },
  });

  return (
    <Modal title={project ? t("projects:edit") : t("projects:new")} onClose={onClose} wide>
      <form className="space-y-3" noValidate onSubmit={handleSubmit((v) => save.mutate(v))}>
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("projects:fields.name")} htmlFor="p-name" error={errors.name?.message}>
            <Input id="p-name" {...register("name")} />
          </Field>
          <Field label={t("projects:fields.client")} htmlFor="p-client" error={errors.client?.message}>
            <Input id="p-client" {...register("client")} />
          </Field>
          <Field label={t("projects:fields.startDate")} htmlFor="p-start" error={errors.start_date?.message}>
            <Input id="p-start" type="date" {...register("start_date")} />
          </Field>
          <Field label={t("projects:fields.endDate")} htmlFor="p-end" error={errors.end_date?.message}>
            <Input id="p-end" type="date" {...register("end_date")} />
          </Field>
          <Field label={t("projects:fields.status")} htmlFor="p-status">
            <Select id="p-status" {...register("status")}>
              {PROJECT_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`enums:projectStatus.${s}`)}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field label={t("projects:fields.description")} htmlFor="p-desc" error={errors.description?.message}>
          <Textarea id="p-desc" {...register("description")} />
        </Field>
        <Field label={t("projects:fields.notes")} htmlFor="p-notes" error={errors.general_notes?.message}>
          <Textarea id="p-notes" rows={4} {...register("general_notes")} />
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
