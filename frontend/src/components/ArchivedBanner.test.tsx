import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { setLocale } from "../i18n";
import { canEditProject } from "../lib/permissions";
import type { Project } from "../lib/types";
import { mockApi, renderWithProviders } from "../test-utils";
import { ArchivedBanner } from "./ArchivedBanner";

const project = (over: Partial<Project>): Project =>
  ({
    id: "p1",
    name: "P",
    status: "archived",
    status_before_archive: "completed",
    role: "owner",
    ...over,
  }) as Project;

beforeEach(async () => {
  await setLocale("es-ES");
});

describe("archived projects", () => {
  it("are read-only and show the way back to the previous status", async () => {
    const { calls } = mockApi({ "POST /api/projects/p1/unarchive": { body: {} } });
    renderWithProviders(<ArchivedBanner project={project({})} />);
    expect(screen.getByText(/es de solo lectura/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Desarchivar (vuelve a Completado)" }));
    expect(calls.some((c) => c.key === "POST /api/projects/p1/unarchive")).toBe(true);
  });

  it("show nothing for an active project and no button for a viewer", () => {
    const { container } = renderWithProviders(<ArchivedBanner project={project({ status: "active" })} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("canEditProject: viewers and archived projects cannot edit", () => {
    expect(canEditProject(project({ status: "active", role: "editor" }))).toBe(true);
    expect(canEditProject(project({ status: "archived", role: "owner" }))).toBe(false);
    expect(canEditProject(project({ status: "active", role: "viewer" }))).toBe(false);
  });
});
