import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../i18n";
import { mockApi, renderWithProviders } from "../test-utils";
import { EvidencePanel } from "./EvidencePanel";

const TEXT = { id: "e1", kind: "text", title: "nmap output", content: "22/tcp open ssh", attachment: null, created_at: "2026-01-01T10:00:00Z" };
const IMAGE = {
  id: "e2",
  kind: "image",
  title: "screenshot",
  content: null,
  created_at: "2026-01-01T10:00:00Z",
  attachment: { id: "a1", original_filename: "shot.png", mime_type: "image/png", size_bytes: 2048, sha256: "ab".repeat(32), previewable: true },
};
const PARENT = { kind: "finding" as const, id: "f1" };
const LIST = "GET /api/projects/p1/findings/f1/evidence";

beforeEach(async () => {
  await setLocale("es-ES");
});
afterEach(() => vi.unstubAllGlobals());

describe("EvidencePanel", () => {
  it("shows text as text, previews only verified images inline and links the plain download", async () => {
    mockApi({ [LIST]: { body: [TEXT, IMAGE] } });
    const { container } = renderWithProviders(<EvidencePanel projectId="p1" parent={PARENT} canEdit />);
    expect(await screen.findByText("22/tcp open ssh")).toBeInTheDocument();
    const img = container.querySelector("img")!;
    expect(img.getAttribute("src")).toBe("/api/projects/p1/evidence/e2/file?inline=true");
    expect(screen.getByRole("link", { name: "Descargar" })).toHaveAttribute("href", "/api/projects/p1/evidence/e2/file");
    expect(screen.getByText(/shot\.png · 2\.0 KB/)).toBeInTheDocument();
  });

  it("does not offer to add or delete evidence to a viewer", async () => {
    mockApi({ [LIST]: { body: [TEXT] } });
    renderWithProviders(<EvidencePanel projectId="p1" parent={PARENT} canEdit={false} />);
    await screen.findByText("nmap output");
    expect(screen.queryByRole("button", { name: "Subir archivo" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Eliminar" })).toBeNull();
  });

  it("uploads a file as multipart to the file endpoint and surfaces a server refusal", async () => {
    const { calls } = mockApi({
      [LIST]: { body: [] },
      "POST /api/projects/p1/findings/f1/evidence/file": {
        status: 422,
        body: { error: { code: "attachment.type_not_allowed", params: {} } },
      },
    });
    renderWithProviders(<EvidencePanel projectId="p1" parent={PARENT} canEdit />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Subir archivo" }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("Título"), "binary");
    await user.upload(within(dialog).getByLabelText("Archivo"), new File(["MZ"], "evil.exe"));
    await user.click(within(dialog).getByRole("button", { name: "Guardar" }));
    expect(await within(dialog).findByText("Este tipo de archivo no está permitido.")).toBeInTheDocument();
    const post = calls.find((c) => c.key.startsWith("POST"))!;
    expect(post.init!.body).toBeInstanceOf(FormData);
    expect((post.init!.body as FormData).get("title")).toBe("binary");
  });

  it("confirms before deleting and then calls the API", async () => {
    const { calls } = mockApi({ [LIST]: { body: [TEXT] }, "DELETE /api/projects/p1/evidence/e1": { status: 204, body: undefined } });
    renderWithProviders(<EvidencePanel projectId="p1" parent={PARENT} canEdit />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Eliminar" }));
    expect(calls.some((c) => c.key.startsWith("DELETE"))).toBe(false);
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("nmap output");
    await user.click(within(dialog).getByRole("button", { name: "Eliminar" }));
    await waitFor(() => expect(calls.some((c) => c.key === "DELETE /api/projects/p1/evidence/e1")).toBe(true));
  });
});
