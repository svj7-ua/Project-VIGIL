import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";

type Handler = (init: RequestInit | undefined, url: string) => { status?: number; body?: unknown };

/** Stubs `fetch` with per-route handlers keyed "METHOD /api/path"; unknown routes answer 404. */
export function mockApi(routes: Record<string, Handler | { status?: number; body?: unknown }>) {
  const calls: { key: string; url: string; init?: RequestInit }[] = [];
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${(init?.method ?? "GET").toUpperCase()} ${url.split("?")[0]}`;
    calls.push({ key, url, init });
    const route = routes[key];
    const res = typeof route === "function" ? route(init, url) : route;
    if (!res) {
      return { ok: false, status: 404, json: async () => ({ error: { code: "error.not_found", params: {} } }) };
    }
    const status = res.status ?? 200;
    return { ok: status < 400, status, json: async () => res.body };
  });
  vi.stubGlobal("fetch", fn);
  return { fn, calls };
}

export const USER = {
  id: "u1",
  username: "ana",
  display_name: "Ana",
  locale: "es-ES",
};

export function renderWithProviders(ui: ReactElement, route = "/") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}
