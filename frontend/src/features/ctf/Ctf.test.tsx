import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { JournalPage } from "../journal/JournalPage";
import { nameScreenshot } from "../journal/JournalForm";
import { ActiveProjectProvider } from "../projects/ActiveProject";
import { FlagsPage } from "./FlagsPage";
import { WalkthroughPage, flagRedactor, sectionOf } from "./WalkthroughPage";

const PROJECT = {
  id: "p1",
  name: "Cap",
  status: "active",
  role: "owner",
  is_ctf: true,
  ctf_platform: "HackTheBox",
  ctf_difficulty: "easy",
  ctf_os: "Linux",
  ctf_author: "someone",
  synopsis: "Easy Linux machine with an **IDOR**.",
  skills_required: "Web enumeration\nPacket capture analysis",
  skills_learned: "- IDOR\n- Linux capabilities",
  description: "",
};
const ENTRY = (over = {}) => ({
  id: "e1",
  project_id: "p1",
  author_id: "u1",
  author_name: "Ana",
  title: "Nmap",
  description: "Three open ports.",
  occurred_at: "2026-03-02T10:00:00Z",
  category: "scanning",
  tool: "nmap",
  command: "nmap -sC -sV 10.10.10.245",
  output: "21/tcp open ftp",
  findings: "",
  tags: [],
  in_report: true,
  target_label: "10.10.10.245",
  port_label: null,
  host_id: "h1",
  port_id: null,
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
  "GET /api/projects/p1/hosts": PAGE([{ id: "h1", name: "cap", ip_address: "10.10.10.245" }]),
  "GET /api/projects/p1/journal/categories": { body: { builtin: [], custom: [] } },
  "GET /api/projects/p1/vulnerabilities": PAGE([]),
  "GET /api/projects/p1/findings": PAGE([]),
  "GET /api/projects/p1/credentials": PAGE([]),
};
const withProject = (ui: JSX.Element) => <ActiveProjectProvider>{ui}</ActiveProjectProvider>;

beforeEach(async () => {
  await setLocale("en");
});
afterEach(() => vi.unstubAllGlobals());

describe("screenshots in the journal", () => {
  it("gives clipboard images a readable unique name and leaves real files alone", () => {
    const when = new Date(2026, 11, 21, 9, 5, 7);
    const pasted = new File(["x"], "image.png", { type: "image/png" });
    expect(nameScreenshot(pasted, 0, when).name).toBe("screenshot-20261221-090507.png");
    expect(nameScreenshot(pasted, 2, when).name).toBe("screenshot-20261221-090507-3.png");
    const named = new File(["x"], "ftp-login.png", { type: "image/png" });
    expect(nameScreenshot(named, 0, when)).toBe(named);
    const text = new File(["x"], "notes.txt", { type: "text/plain" });
    expect(nameScreenshot(text, 0, when)).toBe(text);
  });

  it("a pasted screenshot is uploaded after the entry is saved", async () => {
    const { calls } = mockApi({
      ...BASE,
      "GET /api/projects/p1/journal": PAGE([]),
      "POST /api/projects/p1/journal": { status: 201, body: ENTRY({ id: "new" }) },
      "POST /api/projects/p1/journal/new/attachments": { status: 201, body: ENTRY({ id: "new" }) },
    });
    const user = userEvent.setup();
    renderWithProviders(withProject(<JournalPage />), "/journal");
    await user.click(await screen.findByRole("button", { name: "New entry" }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("Title"), "Dashboard");

    const shot = new File([new Uint8Array([137, 80, 78, 71])], "image.png", { type: "image/png" });
    const clip = (files: File[], text = "") => ({ clipboardData: { files, getData: () => text } });
    fireEvent.paste(within(dialog).getByLabelText("Description"), clip([shot]));
    expect(await within(dialog).findByText(/^screenshot-\d{8}-\d{6}\.png$/)).toBeInTheDocument();

    // Text is not intercepted, even when the clipboard also carries a picture of it.
    fireEvent.paste(within(dialog).getByLabelText("Description"), clip([]));
    fireEvent.paste(within(dialog).getByLabelText("Description"), clip([shot], "copied from a terminal"));
    expect(within(dialog).getAllByText(/^screenshot-\d{8}-\d{6}\.png$/)).toHaveLength(1);

    await user.click(within(dialog).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /api/projects/p1/journal/new/attachments")).toBe(true));
    const upload = calls.find((c) => c.key === "POST /api/projects/p1/journal/new/attachments")!;
    const sent = (upload.init!.body as FormData).get("file") as File;
    expect(sent.name).toMatch(/^screenshot-.*\.png$/);
    const body = JSON.parse(calls.find((c) => c.key === "POST /api/projects/p1/journal")!.init!.body as string);
    expect(body.in_report).toBe(true);
  });

  it("dropped files are queued too", async () => {
    mockApi({ ...BASE, "GET /api/projects/p1/journal": PAGE([]) });
    const user = userEvent.setup();
    renderWithProviders(withProject(<JournalPage />), "/journal");
    await user.click(await screen.findByRole("button", { name: "New entry" }));
    const dialog = await screen.findByRole("dialog");
    const file = new File(["x"], "capture.pcap", { type: "" });
    fireEvent.drop(within(dialog).getByTestId("journal-dropzone"), { dataTransfer: { files: [file], types: ["Files"] } });
    expect(await within(dialog).findByText("capture.pcap")).toBeInTheDocument();
  });

  it("screenshots show on the card without opening the details", async () => {
    mockApi({
      ...BASE,
      "GET /api/projects/p1/journal": PAGE([
        ENTRY({ attachments: [{ id: "a1", original_filename: "idor.png", mime_type: "image/png", size_bytes: 2048, previewable: true }] }),
      ]),
    });
    renderWithProviders(withProject(<JournalPage />), "/journal");
    const img = await screen.findByRole("img", { name: "idor.png" });
    expect(img).toHaveAttribute("src", "/api/projects/p1/journal/e1/attachments/a1/file?inline=true");
    expect(screen.getByRole("button", { name: "Record flag" })).toBeInTheDocument(); // CTF project
  });
});

describe("flags", () => {
  it("records a flag with where and how, and keeps the value hidden until asked", async () => {
    const flag = {
      id: "f1",
      project_id: "p1",
      kind: "user",
      name: "user.txt",
      value: "f1ag",
      captured_at: "2026-03-02T11:00:00Z",
      location: "/home/nathan/user.txt",
      method: "SSH as nathan with the creds from the pcap",
      target_label: "10.10.10.245",
      host_id: "h1",
      journal_entry_id: null,
      created_at: "2026-03-02T11:00:00Z",
      updated_at: "2026-03-02T11:00:00Z",
    };
    const { calls } = mockApi({
      ...BASE,
      "GET /api/projects/p1/journal": PAGE([ENTRY()]),
      "GET /api/projects/p1/flags": { body: [flag] },
      "POST /api/projects/p1/flags": { status: 201, body: { ...flag, id: "f2", kind: "root" } },
    });
    const user = userEvent.setup();
    renderWithProviders(withProject(<FlagsPage />), "/flags");
    expect(await screen.findByText("/home/nathan/user.txt")).toBeInTheDocument();
    expect(screen.queryByText("f1ag")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Show" }));
    expect(screen.getByText("f1ag")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Record flag" }));
    const dialog = await screen.findByRole("dialog");
    await user.selectOptions(within(dialog).getByLabelText("Type"), "root");
    expect(within(dialog).getByLabelText("Name")).toHaveValue("root.txt");
    await user.type(within(dialog).getByLabelText("Flag"), "r00t");
    await user.click(within(dialog).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /api/projects/p1/flags")).toBe(true));
    const body = JSON.parse(calls.find((c) => c.key === "POST /api/projects/p1/flags")!.init!.body as string);
    expect(body).toMatchObject({ kind: "root", name: "root.txt", value: "r00t", journal_entry_id: null });
  });
});

describe("walkthrough report", () => {
  it("lays out the machine like a write-up: header, skills, phases, terminal, screenshots", async () => {
    mockApi({
      ...BASE,
      "GET /api/projects/p1/walkthrough": {
        body: {
          project: PROJECT,
          generated_at: "2026-03-03T00:00:00Z",
          hosts: [{ id: "h1", name: "cap", ip_address: "10.10.10.245", hostname: null, os_name: "Linux", ports: [{ number: 21, protocol: "tcp", state: "open", service: "ftp", product: "vsftpd", version: "3.0.3" }] }],
          sections: [
            { key: "enumeration", entries: [ENTRY()] },
            {
              key: "foothold",
              entries: [
                ENTRY({
                  id: "e2",
                  title: "IDOR",
                  category: "exploitation",
                  command: null,
                  output: null,
                  findings: "Capture 0 belongs to another user",
                  attachments: [{ id: "a1", original_filename: "data0.png", mime_type: "image/png", size_bytes: 1, previewable: true }],
                }),
              ],
            },
          ],
          flags: [{ id: "f1", kind: "root", name: "root.txt", value: "s3cret", captured_at: "2026-03-02T12:00:00Z", location: "/root/root.txt", method: "", target_label: null, host_id: null, journal_entry_id: null, created_at: "", updated_at: "" }],
          credentials: [{ id: "c1", username: "nathan", secret: "Buck3t", kind: "password", hash_type: null, source: "pcap", notes: "", validated: true, target_label: null, port_label: null, host_id: null, port_id: null, created_at: "", updated_at: "" }],
          skipped_entries: 2,
        },
      },
    });
    const user = userEvent.setup();
    renderWithProviders(withProject(<WalkthroughPage />), "/walkthrough");
    expect(await screen.findByRole("heading", { level: 1, name: "Cap" })).toBeInTheDocument();
    expect(screen.getByText("Easy")).toBeInTheDocument();
    expect(screen.getByText("Packet capture analysis")).toBeInTheDocument();
    expect(screen.getByText("Linux capabilities")).toBeInTheDocument(); // "- " bullets stripped
    expect(screen.getByRole("heading", { level: 2, name: "Enumeration" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2, name: "Foothold" })).toBeInTheDocument();
    expect(screen.getByText(/^nmap -sC -sV 10\.10\.10\.245\s+21\/tcp open ftp$/)).toBeInTheDocument(); // terminal: command then output
    expect(screen.getByRole("img", { name: "data0.png" })).toBeInTheDocument();
    expect(screen.getByText("Capture 0 belongs to another user")).toBeInTheDocument();
    expect(screen.getByText(/2 journal entries are left out/)).toBeInTheDocument();
    expect(screen.getByText("Buck3t")).toBeInTheDocument(); // CTF: credentials on by default
    expect(screen.queryByText("s3cret")).toBeNull(); // flag values hidden by default
    await user.click(screen.getByLabelText("Show flag values"));
    expect(screen.getByText("s3cret")).toBeInTheDocument();

    const print = vi.fn();
    vi.stubGlobal("print", print);
    await user.click(screen.getByRole("button", { name: "Print / Save as PDF" }));
    expect(print).toHaveBeenCalled();
  });

  it("hides flag values typed into commands and notes unless they are shown", () => {
    const flags = [{ value: "s3cret" }, { value: "" }, { value: "s3cret-long" }];
    const hide = flagRedactor(flags, false);
    expect(hide("cat root.txt\ns3cret-long and s3cret")).toBe("cat root.txt\n[flag redacted] and [flag redacted]");
    expect(flagRedactor(flags, true)("s3cret")).toBe("s3cret");
    expect(flagRedactor([], false)("nothing")).toBe("nothing");
  });

  it("maps every built-in category to the same section as the backend", () => {
    expect(sectionOf("scanning")).toBe("enumeration");
    expect(sectionOf("credential_discovery")).toBe("foothold");
    expect(sectionOf("persistence")).toBe("post_exploitation");
    expect(sectionOf("my-own")).toBe("notes");
  });
});
