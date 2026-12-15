import type { Project } from "./types";

/** Viewers and archived projects (read-only) cannot change a project's contents. */
export function canEditProject(project: Pick<Project, "role" | "status">): boolean {
  return project.role !== "viewer" && project.status !== "archived";
}
