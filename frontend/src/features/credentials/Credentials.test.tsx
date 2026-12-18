import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { ActiveProjectProvider } from "../projects/ActiveProject";
import { CredentialsPage } from "./CredentialsPage";

const PROJECT = { id: "p1", name: "Lab", status: "active", role: "owner" };
const CRED = {
  id: "c1",
  project_id: "p1",
  username: "admin",
  secret: "Sup3r-Secret!",
  kind: "password",
  hash_type: null,
  source: "config.php",
  notes: "",
  validated: true,
  target_label: "10.0.0.5",
  port_label: "22/tcp",
  host_id: "h1",
  port_id: "pt1",
  created_at: "2026-03-02T10:00:00Z",
  updated_at: "2026-03-02T10:00:00Z",
};
const PAGE = (items: unknown[]) => ({ body: { items, total: items.length, limit: 25, offset: 0 } });

beforeEach(async () => {
  await setLocale("en");
});
afterEach(() => vi.unstubAllGlobals());

const base = (items: unknown[]) => ({
  "GET /api/projects": { body: [PROJECT] },
  "GET /api/projects/p1/hosts": PAGE([]),
  "GET /api/projects/p1/credentials": PAGE(items),
});
const renderPage = () =>
  renderWithProviders(
    <ActiveProjectProvider>
      <CredentialsPage />
    </ActiveProjectProvider>,
  );

describe("CredentialsPage", () => {
  it("hides secrets until asked, warns that storage is plain text and links the target", async () => {
    mockApi(base([CRED]));
    renderPage();
    expect(await screen.findByText("admin")).toBeInTheDocument();
    expect(screen.getByText(/plain text/)).toBeInTheDocument();
    expect(screen.queryByText("Sup3r-Secret!")).toBeNull();
    expect(screen.getByText("••••••••")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "10.0.0.5" })).toHaveAttribute("href", "/hosts/h1");

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Show" }));
    expect(screen.getByText("Sup3r-Secret!")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Hide" }));
    expect(screen.queryByText("Sup3r-Secret!")).toBeNull();
  });

  it("guides the user when there are none", async () => {
    mockApi(base([]));
    renderPage();
    expect(await screen.findByText(/No credentials recorded/)).toBeInTheDocument();
  });

  it("needs a user name or a secret and sends the credential", async () => {
    const { calls } = mockApi({ ...base([]), "POST /api/projects/p1/credentials": { status: 201, body: CRED } });
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole("button", { name: "New credential" }));
    const dialog = await screen.findByRole("dialog");
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findAllByRole("alert")).not.toHaveLength(0);
    expect(calls.some((c) => c.key.startsWith("POST"))).toBe(false);

    await user.type(dialog.querySelector("#cr-user")!, "root");
    await user.type(dialog.querySelector("#cr-secret")!, "toor");
    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /api/projects/p1/credentials")).toBe(true));
    const body = JSON.parse(calls.find((c) => c.key.startsWith("POST"))!.init!.body as string);
    expect(body).toMatchObject({ username: "root", secret: "toor", kind: "password", validated: false, host_id: null });
  });
});
