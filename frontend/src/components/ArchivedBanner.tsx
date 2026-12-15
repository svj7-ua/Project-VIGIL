import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";
import { useErrorText } from "../lib/errors";
import type { Project } from "../lib/types";
import { Button } from "./ui/Button";

/** Shown over an archived project: it is read-only until it is taken out of the archive. */
export function ArchivedBanner({ project }: { project: Project }) {
  const { t } = useTranslation(["projects", "enums"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const unarchive = useMutation({
    mutationFn: () => api<Project>(`/projects/${project.id}/unarchive`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries(),
  });
  if (project.status !== "archived") return null;
  const back = t(`enums:projectStatus.${project.status_before_archive ?? "active"}`);
  return (
    <div role="status" className="mb-4 flex flex-wrap items-center gap-3 rounded border border-border bg-surface-2 px-3 py-2 text-sm">
      <span>🔒 {t("projects:archivedBanner")}</span>
      {project.role !== "viewer" && (
        <Button small disabled={unarchive.isPending} onClick={() => unarchive.mutate()}>
          {t("projects:unarchiveTo", { status: back })}
        </Button>
      )}
      {unarchive.error && <span className="text-sev-high">{errorText(unarchive.error)}</span>}
    </div>
  );
}
