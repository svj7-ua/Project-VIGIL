import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { ActiveProjectProvider } from "../projects/ActiveProject";
import { JournalPage } from "./JournalPage";

const PROJECT = { id: "p1", name: "Lab", status: "active", role: "owner" };
const ENTRY = (over = {}) => ({
  id: "e1",
  project_id: "p1",
  author_id: "u1",
  author_name: "Ana",
  title: "SMB enumeration",
  description: "Listed the shares",
  occurred_at: "2026-03-02T10:00:00Z",
  category: "enumeration",
  tool: "smbclient",
  command: "smbclient -N -L //10.0.0.5",
  output: "Sharename Type",
  findings: "Anonymous login allowed",
  tags: ["smb"],
  target_label: "10.0.0.5",
  port_label: "445/tcp",
  host_id: "h1",
  port_id: "pt1",
  service_id: null,
  vulnerability_id: null,
  finding_id: null,
  credential_id: null,
  attachments: [],
  created_at: "2026-03-02T10:00:00Z",
  updated_at: "2026-03-02T10:00:00Z",
  ...over,
});
const PAGE = (items: unknown[]) => ({ body: { items, total: items.length, limit: 25, offset: 0 } });
const BASE = {
  "GET /api/projects": { body: [PROJECT] },
  "GET /api/projects/p1/hosts": PAGE([{ id: "h1", name: "web-01", ip_address: "10.0.0.5" }]),
  "GET /api/projects/p1/journal/categories": { body: { builtin: [], custom: ["phishing"] } },
};

beforeEach(async () => {
  await setLocale("en");
});
afterEach(() => vi.unstubAllGlobals());

const renderPage = (route = "/journal") =>
  renderWithProviders(
    <ActiveProjectProvider>
      <JournalPage />
    </ActiveProjectProvider>,
    route,
  );

describe("JournalPage", () => {
  it("shows entries grouped by day with their links, command and tags", async () => {
    mockApi({ ...BASE, "GET /api/projects/p1/journal": PAGE([ENTRY()]) });
    renderPage();
    expect(await screen.findByText("SMB enumeration")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "10.0.0.5" })).toHaveAttribute("href", "/hosts/h1");
    expect(screen.getByRole("link", { name: "445/tcp" })).toHaveAttribute("href", "/ports/pt1");
    expect(screen.getByText("#smb")).toBeInTheDocument();
    expect(screen.getByText("smbclient -N -L //10.0.0.5")).toBeInTheDocument();
    expect(screen.getAllByText("Enumeration").length).toBeGreaterThan(0);
  });

  it("guides the user when the journal is empty, and says when filters hide everything", async () => {
    mockApi({ ...BASE, "GET /api/projects/p1/journal": PAGE([]) });
    renderPage();
    expect(await screen.findByText(/Nothing documented yet/)).toBeInTheDocument();
    await userEvent.setup().type(screen.getByLabelText(/Search title/), "zzz");
    expect(await screen.findByText("No entries match these filters.")).toBeInTheDocument();
  });

  it("sends the filters to the API and a link can open it pre-filtered", async () => {
    const { calls } = mockApi({ ...BASE, "GET /api/projects/p1/journal": PAGE([ENTRY()]) });
    renderPage("/journal?host_id=h1&tag=smb");
    await screen.findByText("SMB enumeration");
    const url = calls.filter((c) => c.key === "GET /api/projects/p1/journal").at(-1)!.url;
    expect(url).toContain("host_id=h1");
    expect(url).toContain("tag=smb");
    expect(url).toContain("order=desc");
  });

  it("clicking a tag chip filters by it", async () => {
    const { calls } = mockApi({ ...BASE, "GET /api/projects/p1/journal": PAGE([ENTRY()]) });
    renderPage();
    await userEvent.setup().click(await screen.findByRole("button", { name: "#smb" }));
    await waitFor(() => expect(calls.some((c) => c.url.includes("tag=smb"))).toBe(true));
  });

  it("creates an entry: required title, tool help available, and the exact payload", async () => {
    const { calls } = mockApi({
      ...BASE,
      "GET /api/projects/p1/journal": PAGE([]),
      "GET /api/projects/p1/vulnerabilities": PAGE([]),
      "GET /api/projects/p1/findings": PAGE([]),
      "GET /api/projects/p1/credentials": PAGE([]),
      "POST /api/projects/p1/journal": { status: 201, body: ENTRY({ attachments: [] }) },
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole("button", { name: "New entry" }));
    const dialog = await screen.findByRole("dialog");

    await user.click(within(dialog).getByRole("button", { name: "Save" }));
    expect(await within(dialog).findAllByRole("alert")).not.toHaveLength(0);
    expect(calls.some((c) => c.key.startsWith("POST"))).toBe(false); // nothing sent while invalid

    await user.type(within(dialog).getByLabelText("Title"), "Port scan");
    await user.type(within(dialog).getByLabelText("Tool"), "Nmap");
    await user.type(within(dialog).getByLabelText("Command"), "nmap -sV 10.0.0.5");
    await user.type(within(dialog).getByLabelText("Tags"), "recon, Recon, web");
    expect(within(dialog).getByRole("button", { name: "Help: Nmap" })).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Save" }));

    await waitFor(() => expect(calls.some((c) => c.key === "POST /api/projects/p1/journal")).toBe(true));
    const body = JSON.parse(calls.find((c) => c.key === "POST /api/projects/p1/journal")!.init!.body as string);
    expect(body).toMatchObject({
      title: "Port scan",
      tool: "Nmap",
      command: "nmap -sV 10.0.0.5",
      category: "other",
      tags: ["recon", "Recon", "web"], // the server de-duplicates; the form just splits
      host_id: null,
      output: null,
    });
    expect(body.occurred_at).toMatch(/Z$|[+-]\d\d:\d\d$/); // always with an offset
  });

  it("asks for confirmation before deleting and keeps the entry if the API refuses", async () => {
    const { calls } = mockApi({
      ...BASE,
      "GET /api/projects/p1/journal": PAGE([ENTRY()]),
      "DELETE /api/projects/p1/journal/e1": { status: 404, body: { error: { code: "journal.not_found", params: {} } } },
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole("button", { name: "Delete" }));
    expect(calls.some((c) => c.key.startsWith("DELETE"))).toBe(false);
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Delete" }));
    await waitFor(() => expect(calls.some((c) => c.key.startsWith("DELETE"))).toBe(true));
    expect(screen.getByText("SMB enumeration")).toBeInTheDocument();
  });

  it("a read-only project (archived) offers no way to write", async () => {
    mockApi({
      ...BASE,
      "GET /api/projects": { body: [{ ...PROJECT, status: "archived" }] },
      "GET /api/projects/p1/journal": PAGE([ENTRY()]),
    });
    renderPage();
    await screen.findByText("SMB enumeration");
    expect(screen.queryByRole("button", { name: "New entry" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
  });
});
