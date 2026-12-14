import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { NmapImportDialog } from "./NmapImportDialog";

const PREVIEW = {
  scan_started_at: "2026-01-01T00:00:00Z",
  skipped_hosts: 1,
  hosts: [
    { address: "10.0.0.5", hostname: "web-01", status: "up", os_name: "Linux 5", exists: false, host_id: null, in_scope: true, ports_total: 3, ports_new: 3, ports_changed: 0, ports_unchanged: 0, ports_skipped: 1 },
    { address: "203.0.113.9", hostname: null, status: "up", os_name: null, exists: true, host_id: "h2", in_scope: false, ports_total: 1, ports_new: 0, ports_changed: 1, ports_unchanged: 0, ports_skipped: 0 },
  ],
};
const BASE = "/api/projects/p1/imports/nmap";

beforeEach(async () => {
  await setLocale("es-ES");
});
afterEach(() => vi.unstubAllGlobals());

async function chooseFile() {
  const user = userEvent.setup();
  await user.upload(screen.getByLabelText("Archivo XML de Nmap"), new File(["<nmaprun/>"], "scan.xml", { type: "text/xml" }));
  await user.click(screen.getByRole("button", { name: "Analizar" }));
  return user;
}

describe("NmapImportDialog", () => {
  it("previews, lets you leave an IP out, imports the rest and shows the summary", async () => {
    const { calls } = mockApi({
      [`POST ${BASE}/preview`]: { body: PREVIEW },
      [`POST ${BASE}/apply`]: {
        body: { hosts_created: 1, hosts_updated: 0, hosts_skipped: 0, ports_created: 3, ports_updated: 0, ports_unchanged: 0 },
      },
    });
    renderWithProviders(<NmapImportDialog projectId="p1" onClose={() => {}} />);
    expect(screen.getByRole("button", { name: "Analizar" })).toBeDisabled();
    const user = await chooseFile();

    expect(await screen.findByText("10.0.0.5")).toBeInTheDocument();
    expect(screen.getByText(/Fuera del alcance autorizado/)).toBeInTheDocument();
    expect(screen.getByText("1 puerto omitido (protocolo no admitido)")).toBeInTheDocument();
    expect(calls.some((c) => c.key === `POST ${BASE}/apply`)).toBe(false); // preview writes nothing

    await user.click(screen.getByLabelText("Importar 203.0.113.9")); // leave the out-of-scope one out
    await user.click(screen.getByRole("button", { name: "Importar 1 host" }));

    expect(await screen.findByText("Importación completada.")).toBeInTheDocument();
    expect(screen.getByText("3 puertos creados")).toBeInTheDocument();
    const apply = calls.find((c) => c.key === `POST ${BASE}/apply`)!;
    const form = apply.init!.body as FormData;
    expect(form.getAll("addresses")).toEqual(["10.0.0.5"]);
    expect(form.get("create_hosts")).toBe("true");
  });

  it("cannot import with nothing selected", async () => {
    mockApi({ [`POST ${BASE}/preview`]: { body: PREVIEW } });
    renderWithProviders(<NmapImportDialog projectId="p1" onClose={() => {}} />);
    const user = await chooseFile();
    await user.click(await screen.findByLabelText("Importar 10.0.0.5"));
    await user.click(screen.getByLabelText("Importar 203.0.113.9"));
    expect(screen.getByRole("button", { name: "Importar 0 hosts" })).toBeDisabled();
  });

  it("shows a translated error for a file that is not an Nmap result", async () => {
    mockApi({
      [`POST ${BASE}/preview`]: { status: 422, body: { error: { code: "import.not_nmap", params: {} } } },
    });
    renderWithProviders(<NmapImportDialog projectId="p1" onClose={() => {}} />);
    await chooseFile();
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("No parece un resultado XML de Nmap"));
    expect(screen.getByRole("button", { name: "Analizar" })).toBeInTheDocument(); // can try another file
  });

  it("shows the course commands, saving XML, with every flag explained", async () => {
    mockApi({});
    renderWithProviders(<NmapImportDialog projectId="p1" onClose={() => {}} />);
    const user = userEvent.setup();
    await user.click(screen.getByText("Laboratorio: una sola pasada"));
    expect(screen.getByText("sudo nmap <IP> -p- --open -sSCV -vvv -n -Pn -T5 -oX <nombre>")).toBeInTheDocument();
    expect(screen.getAllByText(/Triple verbose/).length).toBeGreaterThan(0);
    await user.click(screen.getByText("Entorno real: dos pasadas"));
    expect(screen.getByText(/--max-retries 2 --min-rate 2000/)).toBeInTheDocument();
    expect(screen.getByText("ports=$(grep -oP '\\d+(?=/open)' <salida>.gnmap | paste -sd,)")).toBeInTheDocument();
  });
});
