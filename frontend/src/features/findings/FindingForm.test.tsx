import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { FindingForm } from "./FindingForm";

beforeEach(async () => {
  await setLocale("es-ES");
});
afterEach(() => vi.unstubAllGlobals());

const VULN = { id: "v1", title: "Weak TLS", severity: "high" };

describe("FindingForm", () => {
  it("needs a title and does not call the API until the form is valid", async () => {
    const { calls } = mockApi({ "GET /api/projects/p1/vulnerabilities": { body: { items: [], total: 0 } } });
    renderWithProviders(<FindingForm projectId="p1" onClose={() => {}} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Guardar" }));
    expect(await screen.findAllByRole("alert")).not.toHaveLength(0);
    expect(calls.some((c) => c.key.startsWith("POST"))).toBe(false);
  });

  it("finds vulnerabilities through the server search and sends the linked ids", async () => {
    const { calls } = mockApi({
      "GET /api/projects/p1/vulnerabilities": (_init, url) => ({
        body: { items: url.includes("q=tls") || !url.includes("q=") ? [VULN] : [], total: 1 },
      }),
      "POST /api/projects/p1/findings": { status: 201, body: { id: "f1" } },
    });
    renderWithProviders(<FindingForm projectId="p1" onClose={() => {}} />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Título"), "Report");
    const group = screen.getByRole("group", { name: /Vulnerabilidades relacionadas/ });
    await user.type(within(group).getByPlaceholderText("Buscar vulnerabilidad…"), "tls");
    await waitFor(() => expect(calls.some((c) => c.url.includes("q=tls"))).toBe(true));
    await user.selectOptions(within(group).getByLabelText("Vincular vulnerabilidad"), "v1");
    await user.click(within(group).getByRole("button", { name: "Vincular vulnerabilidad" }));
    expect(within(group).getByText("[Alta] Weak TLS")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /api/projects/p1/findings")).toBe(true));
    const body = JSON.parse(calls.find((c) => c.key.startsWith("POST"))!.init!.body as string);
    expect(body).toMatchObject({ title: "Report", vulnerability_ids: ["v1"], assets: [], severity: "medium", status: "draft" });
  });
});
