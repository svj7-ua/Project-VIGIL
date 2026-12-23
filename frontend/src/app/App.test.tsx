import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import i18n, { setLocale } from "../i18n";
import { USER, mockApi, renderWithProviders } from "../test-utils";
import { App } from "./App";

const HEALTH = { body: { status: "ok", version: "0.1.0", database: "ok" } };
const LOGGED_IN = {
  "GET /api/auth/me": { body: USER },
  "GET /api/auth/status": { body: { setup_required: false, auth_required: false } },
  "GET /api/health": HEALTH,
  "GET /api/projects": { body: [] },
};

beforeEach(async () => {
  await setLocale("es-ES");
});
afterEach(() => vi.unstubAllGlobals());

describe("App when signed in", () => {
  it("renders the 12 main sections in Spanish", async () => {
    mockApi(LOGGED_IN);
    renderWithProviders(<App />);
    const nav = await screen.findByRole("navigation", { name: "Navegación principal" });
    expect(nav.querySelectorAll("a")).toHaveLength(14);
    expect(screen.getAllByText("Vulnerabilidades").length).toBeGreaterThan(0);
  });

  it("shows a not-found page for unknown routes", async () => {
    mockApi(LOGGED_IN);
    renderWithProviders(<App />, "/no-such-page");
    expect(await screen.findByText("Página no encontrada")).toBeInTheDocument();
  });

  it("switches language to English at runtime and updates <html lang>", async () => {
    mockApi({ ...LOGGED_IN, "PATCH /api/auth/me": { body: { ...USER, locale: "en" } } });
    renderWithProviders(<App />);
    await screen.findByRole("navigation");
    fireEvent.change(screen.getAllByLabelText("Idioma")[0], { target: { value: "en" } });
    expect(await screen.findAllByText("Vulnerabilities")).not.toHaveLength(0);
    expect(document.documentElement.lang).toBe("en");
    expect(i18n.language).toBe("en");
  });

  it("asks to create a project when there is none", async () => {
    mockApi(LOGGED_IN);
    renderWithProviders(<App />, "/hosts");
    expect(await screen.findByText("Selecciona o crea un proyecto para continuar.")).toBeInTheDocument();
  });
});

describe("personal mode and account mode", () => {
  it("goes straight into the app, with no sign-out button, when accounts are off", async () => {
    mockApi(LOGGED_IN);
    renderWithProviders(<App />);
    await screen.findByRole("navigation", { name: "Navegación principal" });
    expect(screen.queryByRole("button", { name: "Cerrar sesión" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Iniciar sesión" })).not.toBeInTheDocument();
  });

  it("shows the sign-out button when accounts are on", async () => {
    mockApi({ ...LOGGED_IN, "GET /api/auth/status": { body: { setup_required: false, auth_required: true } } });
    renderWithProviders(<App />);
    expect(await screen.findByRole("button", { name: "Cerrar sesión" })).toBeInTheDocument();
  });
});

describe("when the session cannot be read", () => {
  it("offers a retry instead of a login form that cannot work in personal mode", async () => {
    let up = false;
    mockApi({
      "GET /api/auth/me": () =>
        up ? { body: USER } : { status: 500, body: { error: { code: "internal", params: {} } } },
      "GET /api/auth/status": { body: { setup_required: false, auth_required: false } },
      "GET /api/projects": { body: [] },
      "GET /api/health": HEALTH,
    });
    renderWithProviders(<App />);
    const retry = await screen.findByRole("button", { name: "Reintentar" });
    expect(screen.queryByRole("heading", { name: "Iniciar sesión" })).not.toBeInTheDocument();
    up = true;
    await userEvent.setup().click(retry);
    expect(await screen.findByRole("navigation", { name: "Navegación principal" })).toBeInTheDocument();
  });
});

describe("App when signed out", () => {
  it("shows the login page instead of the app and never the navigation", async () => {
    mockApi({
      "GET /api/auth/me": { status: 401, body: { error: { code: "auth.required", params: {} } } },
      "GET /api/auth/status": { body: { setup_required: false, auth_required: true } },
    });
    renderWithProviders(<App />);
    expect(await screen.findByRole("heading", { name: "Iniciar sesión" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
  });

  it("shows the first-run setup when no account exists", async () => {
    mockApi({
      "GET /api/auth/me": { status: 401, body: { error: { code: "auth.required", params: {} } } },
      "GET /api/auth/status": { body: { setup_required: true, auth_required: true } },
    });
    renderWithProviders(<App />);
    expect(await screen.findByRole("heading", { name: "Configuración inicial" })).toBeInTheDocument();
  });

  it("shows a translated error for wrong credentials and stays on the login page", async () => {
    mockApi({
      "GET /api/auth/me": { status: 401, body: { error: { code: "auth.required", params: {} } } },
      "GET /api/auth/status": { body: { setup_required: false, auth_required: true } },
      "POST /api/auth/login": {
        status: 401,
        body: { error: { code: "auth.invalid_credentials", params: {} } },
      },
    });
    renderWithProviders(<App />);
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Usuario"), "ana");
    await user.type(screen.getByLabelText("Contraseña"), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Usuario o contraseña incorrectos.");
  });

  it("validates required fields client-side without calling the API", async () => {
    const { calls } = mockApi({
      "GET /api/auth/me": { status: 401, body: { error: { code: "auth.required", params: {} } } },
      "GET /api/auth/status": { body: { setup_required: false, auth_required: true } },
    });
    renderWithProviders(<App />);
    await userEvent.setup().click(await screen.findByRole("button", { name: "Entrar" }));
    await waitFor(() => expect(screen.getAllByText("Campo obligatorio")).toHaveLength(2));
    expect(calls.some((c) => c.key === "POST /api/auth/login")).toBe(false);
  });
});

describe("session transitions", () => {
  it("moves to the app right after login without a reload, and back to login on logout", async () => {
    let loggedIn = false;
    mockApi({
      "GET /api/auth/me": () =>
        loggedIn ? { body: USER } : { status: 401, body: { error: { code: "auth.required", params: {} } } },
      "GET /api/auth/status": { body: { setup_required: false, auth_required: true } },
      "POST /api/auth/login": () => {
        loggedIn = true;
        return { body: USER };
      },
      "POST /api/auth/logout": () => {
        loggedIn = false;
        return { status: 204 };
      },
      "GET /api/projects": { body: [] },
      "GET /api/health": HEALTH,
    });
    renderWithProviders(<App />);
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Usuario"), "ana");
    await user.type(screen.getByLabelText("Contraseña"), "correct-horse-battery");
    await user.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("navigation", { name: "Navegación principal" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Cerrar sesión" }));
    expect(await screen.findByRole("heading", { name: "Iniciar sesión" })).toBeInTheDocument();
  });
});
