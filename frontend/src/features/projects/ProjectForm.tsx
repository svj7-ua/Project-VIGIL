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
import { CTF_DIFFICULTIES, CTF_PLATFORMS, PROJECT_STATUSES } from "../../lib/types";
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
    is_ctf: z.boolean(),
    ctf_platform: z.string().trim().max(64, "invalid"),
    ctf_difficulty: z.enum(["", ...CTF_DIFFICULTIES]),
    ctf_os: z.string().trim().max(32, "invalid"),
    ctf_author: z.string().trim().max(200, "invalid"),
    synopsis: z.string().max(20000, "invalid"),
    skills_required: z.string().max(20000, "invalid"),
    skills_learned: z.string().max(20000, "invalid"),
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
    watch,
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
      is_ctf: project?.is_ctf ?? false,
      ctf_platform: project?.ctf_platform ?? "",
      ctf_difficulty: (project?.ctf_difficulty as Values["ctf_difficulty"] | null) ?? "",
      ctf_os: project?.ctf_os ?? "",
      ctf_author: project?.ctf_author ?? "",
      synopsis: project?.synopsis ?? "",
      skills_required: project?.skills_required ?? "",
      skills_learned: project?.skills_learned ?? "",
    },
  });

  const save = useMutation({
    mutationFn: (v: Values) => {
      const body = {
        ...v,
        client: v.client || null,
        end_date: v.end_date || null,
        ctf_platform: v.ctf_platform || null,
        ctf_difficulty: v.ctf_difficulty || null,
        ctf_os: v.ctf_os || null,
        ctf_author: v.ctf_author || null,
      };
      return project
        ? send<Project>("PATCH", `/projects/${project.id}`, body)
        : send<Project>("POST", "/projects", body);
    },
    onSuccess: (saved) => {
      void qc.invalidateQueries({ queryKey: projectsQueryKey });
      void invalidateProjectData(qc, saved.id); // walkthrough header, dashboard
      onSaved?.(saved);
      onClose();
    },
  });

  const isCtf = watch("is_ctf");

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
        <fieldset className="space-y-3 rounded border border-border p-3">
          <legend className="px-1 text-xs font-medium text-muted">{t("projects:ctf.legend")}</legend>
          <Checkbox id="p-ctf" label={t("projects:ctf.enable")} {...register("is_ctf")} />
          <p className="text-xs text-muted">{t("projects:ctf.hint")}</p>
          {isCtf && (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label={t("projects:ctf.platform")} htmlFor="p-platform" error={errors.ctf_platform?.message}>
                  <Input id="p-platform" list="p-platforms" autoComplete="off" {...register("ctf_platform")} />
                  <datalist id="p-platforms">
                    {CTF_PLATFORMS.map((x) => (
                      <option key={x} value={x} />
                    ))}
                  </datalist>
                </Field>
                <Field label={t("projects:ctf.difficulty")} htmlFor="p-difficulty">
                  <Select id="p-difficulty" {...register("ctf_difficulty")}>
                    <option value="">—</option>
                    {CTF_DIFFICULTIES.map((d) => (
                      <option key={d} value={d}>
                        {t(`projects:ctf.difficulties.${d}`)}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field label={t("projects:ctf.os")} htmlFor="p-os" error={errors.ctf_os?.message}>
                  <Input id="p-os" list="p-oses" autoComplete="off" {...register("ctf_os")} />
                  <datalist id="p-oses">
                    <option value="Linux" />
                    <option value="Windows" />
                    <option value="FreeBSD" />
                    <option value="Other" />
                  </datalist>
                </Field>
                <Field label={t("projects:ctf.author")} htmlFor="p-author" error={errors.ctf_author?.message}>
                  <Input id="p-author" {...register("ctf_author")} />
                </Field>
              </div>
              <Field label={t("projects:ctf.synopsis")} htmlFor="p-synopsis" hint={t("projects:ctf.synopsisHint")} error={errors.synopsis?.message}>
                <Textarea id="p-synopsis" rows={3} {...register("synopsis")} />
              </Field>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label={t("projects:ctf.skillsRequired")} htmlFor="p-skills-req" hint={t("projects:ctf.onePerLine")}>
                  <Textarea id="p-skills-req" rows={3} {...register("skills_required")} />
                </Field>
                <Field label={t("projects:ctf.skillsLearned")} htmlFor="p-skills-learned" hint={t("projects:ctf.onePerLine")}>
                  <Textarea id="p-skills-learned" rows={3} {...register("skills_learned")} />
                </Field>
              </div>
            </>
          )}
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
