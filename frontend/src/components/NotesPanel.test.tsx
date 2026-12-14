import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../i18n";
import { mockApi, renderWithProviders } from "../test-utils";
import { NotesPanel } from "./NotesPanel";

const NOTE = (over = {}) => ({
  id: "n1",
  body: "first **note**",
  author_name: "Ana",
  can_edit: true,
  created_at: "2026-01-01T10:00:00Z",
  updated_at: "2026-01-01T10:00:00Z",
  ...over,
});
const PAGE = (items: unknown[]) => ({ body: { items, total: items.length, limit: 100, offset: 0 } });

beforeEach(async () => {
  await setLocale("es-ES");
});
afterEach(() => vi.unstubAllGlobals());

describe("NotesPanel", () => {
  it("lists notes as Markdown and offers edit/delete only on what the user may change", async () => {
    mockApi({
      "GET /api/projects/p1/notes": PAGE([NOTE(), NOTE({ id: "n2", body: "someone else's", can_edit: false })]),
    });
    renderWithProviders(<NotesPanel projectId="p1" target={{ host_id: "h1" }} canWrite />);
    expect(await screen.findByText("note")).toBeInstanceOf(HTMLElement);
    expect(screen.getByText("note").tagName).toBe("STRONG");
    expect(screen.getAllByRole("button", { name: "Editar" })).toHaveLength(1);
  });

  it("sends the note with its target and clears the box; a viewer gets no form", async () => {
    const { calls } = mockApi({
      "GET /api/projects/p1/notes": PAGE([]),
      "POST /api/projects/p1/notes": { status: 201, body: NOTE() },
    });
    const { unmount } = renderWithProviders(<NotesPanel projectId="p1" target={{ host_id: "h1" }} canWrite />);
    const user = userEvent.setup();
    const box = await screen.findByPlaceholderText(/Escribe una nota/);
    expect(screen.getByRole("button", { name: "Añadir nota" })).toBeDisabled();
    await user.type(box, "hola");
    await user.click(screen.getByRole("button", { name: "Añadir nota" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /api/projects/p1/notes")).toBe(true));
    const body = JSON.parse(calls.find((c) => c.key.startsWith("POST"))!.init!.body as string);
    expect(body).toEqual({ body: "hola", host_id: "h1" });
    await waitFor(() => expect(box).toHaveValue(""));
    unmount();

    mockApi({ "GET /api/projects/p1/notes": PAGE([]) });
    renderWithProviders(<NotesPanel projectId="p1" target={{ host_id: "h1" }} canWrite={false} />);
    await screen.findByText("Sin notas.");
    expect(screen.queryByPlaceholderText(/Escribe una nota/)).toBeNull();
  });

  it("asks for confirmation before deleting and shows the API error", async () => {
    const { calls } = mockApi({
      "GET /api/projects/p1/notes": PAGE([NOTE()]),
      "DELETE /api/projects/p1/notes/n1": { status: 403, body: { error: { code: "note.not_author", params: {} } } },
    });
    renderWithProviders(<NotesPanel projectId="p1" target={{ finding_id: "f1" }} canWrite />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Eliminar" }));
    expect(calls.some((c) => c.key.startsWith("DELETE"))).toBe(false); // nothing yet
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Eliminar" }));
    expect(await screen.findByText(/autor o el propietario/)).toBeInTheDocument();
  });
});
