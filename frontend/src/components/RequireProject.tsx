import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { useActiveProject } from "../features/projects/ActiveProject";
import type { Project } from "../lib/types";
import { Loading } from "./ui/States";

/** Renders its children only when a project is selected; otherwise guides the user to create one. */
export function RequireProject({ children }: { children: (project: Project) => ReactNode }) {
  const { t } = useTranslation();
  const { project, loading } = useActiveProject();
  if (loading) return <Loading />;
  if (!project) {
    return (
      <div className="rounded border border-dashed border-border p-8 text-center">
        <p className="mb-3 text-sm text-muted">{t("project.needed")}</p>
        <Link to="/projects" className="text-accent underline">
          {t("project.goToProjects")}
        </Link>
      </div>
    );
  }
  return <>{children(project)}</>;
}
