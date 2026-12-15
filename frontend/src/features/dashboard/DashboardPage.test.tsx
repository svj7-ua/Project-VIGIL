import { screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { Overview } from "./DashboardPage";

const KEYS = (keys: string[], counts: number[]) => keys.map((key, i) => ({ key, count: counts[i] ?? 0 }));
const DASH = {
  counts: { targets: 2, hosts: 5, hosts_up: 3, open_ports: 9, services: 7, vulnerabilities: 6, findings: 1, evidence: 4 },
  vulnerabilities_by_severity: KEYS(["critical", "high", "medium", "low", "info"], [2, 3, 1, 0, 0]),
  vulnerabilities_by_status: KEYS(["open"], [6]),
  findings_by_status: KEYS(["draft", "open", "confirmed", "accepted_risk", "remediated", "false_positive"], [1]),
  top_services: [{ key: "ssh", count: 4 }],
  recent_assets: [
    { kind: "host", id: "h1", host_id: "h1", label: "web-01", detail: "10.0.0.1", first_seen_at: "2026-01-02T10:00:00Z" },
    { kind: "port", id: "p1", host_id: "h1", label: "web-01:22/tcp", detail: "ssh", first_seen_at: "2026-01-02T09:00:00Z" },
  ],
  recent_activity: [
    { id: "a1", entity_type: "host", entity_id: "h1", action: "created", summary: "web-01", changes: {}, occurred_at: "2026-01-02T10:00:00Z", user_id: "u1", user_name: "Ana" },
  ],
};

beforeEach(async () => {
  await setLocale("es-ES");
});
afterEach(() => vi.unstubAllGlobals());

describe("Dashboard", () => {
  it("shows totals, charts that link to filtered lists, recent items and exports", async () => {
    mockApi({ "GET /api/projects/p1/dashboard": { body: DASH } });
    renderWithProviders(<Overview projectId="p1" />);
    expect(await screen.findByText("Vulnerabilidades activas")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Puertos abiertos/ })).toHaveAttribute("href", "/ports?state=open");
    expect(screen.getByRole("link", { name: /Crítica/ })).toHaveAttribute("href", "/vulnerabilities?severity=critical&active=true");
    expect(screen.getByRole("link", { name: /Borrador/ })).toHaveAttribute("href", "/findings?status=draft");
    expect(screen.getByRole("link", { name: "web-01:22/tcp" })).toHaveAttribute("href", "/hosts/h1");
    expect(screen.getByText(/Ana creó host/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Proyecto completo (JSON)" })).toHaveAttribute("href", "/api/projects/p1/export.json");
    expect(screen.getByRole("link", { name: "Hallazgos" })).toHaveAttribute("href", "/api/projects/p1/export/findings.csv");
    expect(screen.getByRole("link", { name: "Generar informe PDF" })).toHaveAttribute("href", "/api/projects/p1/report.pdf?lang=es-ES");
    expect(screen.queryByText(/aún no tiene datos/)).toBeNull();
  });

  it("invites to add the first data when the project is empty", async () => {
    const zero = { ...DASH, counts: Object.fromEntries(Object.keys(DASH.counts).map((k) => [k, 0])), recent_assets: [], recent_activity: [], top_services: [] };
    mockApi({ "GET /api/projects/p1/dashboard": { body: zero } });
    renderWithProviders(<Overview projectId="p1" />);
    expect(await screen.findByText(/aún no tiene datos/)).toBeInTheDocument();
  });
});
