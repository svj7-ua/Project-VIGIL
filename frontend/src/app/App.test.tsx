import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import i18n, { setLocale } from "../i18n";
import { App } from "./App";

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("App shell", () => {
  beforeEach(async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: "ok", version: "0.1.0", database: "ok" }),
      }),
    );
    await setLocale("es-ES");
  });

  it("renders the 8 main sections in Spanish", () => {
    renderApp();
    const nav = screen.getByRole("navigation", { name: "Navegación principal" });
    expect(nav.querySelectorAll("a")).toHaveLength(8);
    expect(screen.getAllByText("Vulnerabilidades").length).toBeGreaterThan(0);
  });

  it("shows a not-found page for unknown routes", () => {
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/no-such-page"]}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(screen.getByText("Página no encontrada")).toBeInTheDocument();
  });

  it("switches language to English at runtime and updates <html lang>", async () => {
    renderApp();
    fireEvent.change(screen.getByLabelText("Idioma"), { target: { value: "en" } });
    expect(await screen.findAllByText("Vulnerabilities")).not.toHaveLength(0);
    expect(document.documentElement.lang).toBe("en");
    expect(i18n.language).toBe("en");
  });
});
