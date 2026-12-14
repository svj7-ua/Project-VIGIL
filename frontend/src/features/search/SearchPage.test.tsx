import { screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { Results, hitPath } from "./SearchPage";

beforeEach(async () => {
  await setLocale("es-ES");
});
afterEach(() => vi.unstubAllGlobals());

describe("hitPath", () => {
  it("sends each hit to the page of what it belongs to", () => {
    const hit = (link_kind: string, link_id: string | null = "x1") =>
      hitPath({ kind: "note", id: "n", title: "a b", link_kind, link_id } as never);
    expect(hit("host")).toBe("/hosts/x1");
    expect(hit("vulnerability")).toBe("/vulnerabilities/x1");
    expect(hit("finding")).toBe("/findings/x1");
    expect(hit("target")).toBe("/hosts?tab=scope&q=a%20b");
    expect(hit("project", null)).toBe("/projects");
  });
});

describe("Results", () => {
  it("groups the hits, shows totals and never renders HTML from them", async () => {
    const { calls } = mockApi({
      "GET /api/projects/p1/search": {
        body: {
          q: "ssh",
          groups: [
            { kind: "vulnerability", total: 12, items: [{ kind: "vulnerability", id: "v1", title: "<img src=x onerror=alert(1)> weak ssh", detail: "CVE-2024-1", severity: "high", link_kind: "vulnerability", link_id: "v1" }] },
            { kind: "host", total: 1, items: [{ kind: "host", id: "h1", title: "ssh-box", detail: "10.0.0.1", severity: null, link_kind: "host", link_id: "h1" }] },
          ],
        },
      },
    });
    const { container } = renderWithProviders(<Results projectId="p1" q="ssh" />);
    expect(await screen.findByRole("heading", { name: /Vulnerabilidades/ })).toHaveTextContent("12 resultados en total");
    expect(screen.getByRole("link", { name: /weak ssh/ })).toHaveAttribute("href", "/vulnerabilities/v1");
    expect(screen.getByRole("link", { name: "ssh-box" })).toHaveAttribute("href", "/hosts/h1");
    expect(container.querySelector("img")).toBeNull();
    expect(calls[0].key).toBe("GET /api/projects/p1/search");
  });

  it("does not query for fewer than 2 characters and reports empty results", async () => {
    const { calls } = mockApi({ "GET /api/projects/p1/search": { body: { q: "zz", groups: [] } } });
    const { unmount } = renderWithProviders(<Results projectId="p1" q="a" />);
    expect(screen.getByText("Escribe al menos 2 caracteres.")).toBeInTheDocument();
    expect(calls).toHaveLength(0);
    unmount();
    renderWithProviders(<Results projectId="p1" q="zz" />);
    expect(await screen.findByText(/Sin resultados para «zz»/)).toBeInTheDocument();
  });
});
