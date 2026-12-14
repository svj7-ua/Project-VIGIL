import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { readFileSync } from "node:fs";

// Throwaway account in a throwaway database (see start-server.mjs); not a real credential.
const USER = "tester";
const PASSWORD = "e2e-test-password-1234";

// 1x1 transparent PNG.
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
  "base64",
);

async function dialog(page: Page) {
  const d = page.getByRole("dialog");
  await expect(d).toBeVisible();
  return d;
}

async function go(page: Page, nav: string) {
  await page.getByRole("navigation").getByRole("link", { name: nav, exact: true }).click();
}

test.describe.serial("main flow (es-ES)", () => {
  test("first-run setup creates the admin and signs in", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Configuración inicial" })).toBeVisible();
    await page.getByLabel("Usuario").fill(USER);
    await page.getByLabel("Contraseña", { exact: true }).fill(PASSWORD);
    await page.getByLabel("Repite la contraseña").fill(PASSWORD);
    await page.getByRole("button", { name: "Crear cuenta" }).click();
    await expect(page.getByRole("heading", { name: "Panel" })).toBeVisible();
  });

  test("records a project, host, port, vulnerability and finding with evidence and a note", async ({ page }) => {
    await login(page);

    await go(page, "Proyectos");
    await page.getByRole("button", { name: "Nuevo proyecto" }).click();
    let d = await dialog(page);
    await d.getByLabel("Nombre", { exact: true }).fill("Auditoría E2E");
    await d.getByLabel("Cliente u organización").fill("ACME");
    await d.getByRole("button", { name: "Guardar" }).click();
    await expect(page.locator("main").getByText("Auditoría E2E").first()).toBeVisible();

    await go(page, "Objetivos y hosts");
    await page.getByRole("button", { name: "Nuevo host" }).click();
    d = await dialog(page);
    await d.getByLabel("Nombre", { exact: true }).fill("web-01");
    await d.getByLabel("Dirección IP").fill("10.0.0.5");
    await d.getByRole("button", { name: "Guardar" }).click();
    await expect(page.locator("main").getByText("web-01").first()).toBeVisible();

    // Ports are added from the host's detail page.
    await page.locator("main").getByText("web-01").first().click();
    await page.getByRole("button", { name: "Añadir puerto" }).click();
    d = await dialog(page);
    await d.getByLabel("Puerto", { exact: true }).fill("443");
    await d.getByLabel("Estado").selectOption("open");
    await d.getByLabel("Nombre del servicio").fill("https");
    await d.getByRole("button", { name: "Guardar" }).click();
    await expect(page.locator("main").getByText("https").first()).toBeVisible();

    await go(page, "Vulnerabilidades");
    await page.getByRole("button", { name: "Nueva vulnerabilidad" }).click();
    d = await dialog(page);
    await d.getByLabel("Título").fill("TLS 1.0 habilitado");
    await d.getByLabel("Host", { exact: true }).selectOption({ label: "web-01 (10.0.0.5)" });
    await d.getByLabel("CVE").fill("CVE-2011-3389");
    await d.getByLabel("Severidad").selectOption("high");
    await d.getByRole("button", { name: "Guardar" }).click();
    await expect(page.locator("main").getByText("TLS 1.0 habilitado").first()).toBeVisible();

    await go(page, "Hallazgos");
    await page.getByRole("button", { name: "Nuevo hallazgo" }).click();
    d = await dialog(page);
    await d.getByLabel("Título").fill("Cifrado débil en el servicio web");
    const vulns = d.getByRole("group", { name: /Vulnerabilidades relacionadas/ });
    await vulns.getByRole("combobox", { name: "Vincular vulnerabilidad" }).selectOption({ index: 1 });
    await vulns.getByRole("button", { name: "Vincular vulnerabilidad" }).click();
    await d.getByRole("button", { name: "Guardar" }).click();
    await page.locator("main").getByText("Cifrado débil en el servicio web").first().click();

    // Evidence: text and a PNG.
    await page.getByRole("button", { name: "Añadir texto" }).click();
    d = await dialog(page);
    await d.getByLabel("Título").fill("Salida de sslscan");
    await d.getByLabel("Contenido").fill("TLSv1.0 enabled");
    await d.getByRole("button", { name: "Guardar" }).click();
    await expect(page.getByText("TLSv1.0 enabled")).toBeVisible();

    await page.getByRole("button", { name: "Subir archivo" }).click();
    d = await dialog(page);
    await d.getByLabel("Título").fill("Captura");
    await d.getByLabel("Archivo").setInputFiles({ name: "captura.png", mimeType: "image/png", buffer: PNG });
    await d.getByRole("button", { name: "Guardar" }).click();
    await expect(page.getByRole("link", { name: "Descargar" })).toBeVisible();
    await expect(page.locator("img[src*='inline=true']")).toBeVisible();

    // A note containing HTML must be shown as text, never executed.
    await page.getByPlaceholder(/Escribe una nota/).fill("Probar <script>window.__pwned = true</script> **ahora**");
    await page.getByRole("button", { name: "Añadir nota" }).click();
    await expect(page.getByText("<script>window.__pwned = true</script>", { exact: false })).toBeVisible();
    expect(await page.evaluate(() => (window as unknown as { __pwned?: boolean }).__pwned)).toBeUndefined();
    await expect(page.locator("article strong, li strong, p strong").filter({ hasText: "ahora" })).toBeVisible();
  });

  test("searches, exports and switches language", async ({ page }) => {
    await login(page);

    await page.getByRole("searchbox", { name: "Buscar en el proyecto" }).fill("CVE-2011");
    await page.keyboard.press("Enter");
    await expect(page.getByRole("heading", { name: "Búsqueda" })).toBeVisible();
    await expect(page.locator("main").getByText("TLS 1.0 habilitado").first()).toBeVisible();

    await go(page, "Panel");
    const [json] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("link", { name: "Proyecto completo (JSON)" }).click(),
    ]);
    const data = JSON.parse(readFileSync(await json.path(), "utf-8"));
    expect(data.vigil_export_version).toBe(1);
    expect(JSON.stringify(data)).toContain("TLS 1.0 habilitado");
    expect(JSON.stringify(data)).not.toContain(PASSWORD);

    const [csv] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("link", { name: "Vulnerabilidades", exact: true }).last().click(),
    ]);
    expect(readFileSync(await csv.path(), "utf-8")).toContain("TLS 1.0 habilitado");

    await page.getByLabel("Idioma").selectOption("en");
    await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
    await expect(page.getByRole("navigation").getByRole("link", { name: "Vulnerabilities" })).toBeVisible();
    await page.getByLabel("Language").selectOption("es-ES");
    await expect(page.getByRole("heading", { name: "Panel" })).toBeVisible();
  });

  test("logging out ends the session", async ({ page }) => {
    await login(page);
    await page.getByRole("button", { name: "Cerrar sesión" }).click();
    await expect(page.getByRole("heading", { name: "Iniciar sesión" })).toBeVisible();
    await page.goto("/vulnerabilities");
    await expect(page.getByRole("heading", { name: "Iniciar sesión" })).toBeVisible();
    await expect(page.getByText("TLS 1.0 habilitado")).toHaveCount(0);
  });
});

async function login(page: Page) {
  await page.goto("/");
  if (await page.getByRole("heading", { name: "Iniciar sesión" }).isVisible()) {
    await page.getByLabel("Usuario").fill(USER);
    await page.getByLabel("Contraseña", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Entrar" }).click();
  }
  await expect(page.getByRole("heading", { name: /Panel|Dashboard/ })).toBeVisible();
}
