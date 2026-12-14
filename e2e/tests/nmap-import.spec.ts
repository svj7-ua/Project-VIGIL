import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const XML = readFileSync(join(__dirname, "nmap-sample.xml"));

async function openImport(page: Page) {
  await page.goto("/hosts");
  await page.getByRole("button", { name: "Importar Nmap" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Archivo XML de Nmap").setInputFiles({ name: "scan.xml", mimeType: "text/xml", buffer: XML });
  await dialog.getByRole("button", { name: "Analizar" }).click();
  await expect(dialog.getByText("10.0.0.5")).toBeVisible();
  return dialog;
}

test.describe.serial("nmap import", () => {
  test("a project to import into", async ({ page }) => {
    await page.goto("/projects");
    await page.getByRole("button", { name: "Nuevo proyecto" }).click();
    const d = page.getByRole("dialog");
    await d.getByLabel("Nombre", { exact: true }).fill("Importación Nmap");
    await d.getByRole("button", { name: "Guardar" }).click();
    await expect(page.locator("main").getByText("Importación Nmap").first()).toBeVisible();
  });

  test("imports one IP, then the rest, without duplicates on re-import", async ({ page }) => {
    let dialog = await openImport(page);
    // Only the web server.
    await dialog.getByLabel("Importar 2001:db8::1").uncheck();
    await dialog.getByLabel("Importar 10.0.0.6").uncheck();
    await dialog.getByRole("button", { name: "Importar 1 host" }).click();
    await expect(dialog.getByText("1 host creado")).toBeVisible();
    await expect(dialog.getByText("4 puertos creados")).toBeVisible();
    await dialog.getByRole("button", { name: "Cerrar", exact: true }).last().click();
    await expect(page.locator("main").getByText("web-01.example.com").first()).toBeVisible();
    await expect(page.locator("main").getByText("v6.example.com")).toHaveCount(0);

    // Again with everything: the first host is only updated, the other two are created.
    dialog = await openImport(page);
    await dialog.getByRole("button", { name: "Importar 3 hosts" }).click();
    await expect(dialog.getByText("2 hosts creados")).toBeVisible();
    await expect(dialog.getByText("4 puertos sin cambios (observación añadida)")).toBeVisible();
    await dialog.getByRole("button", { name: "Cerrar", exact: true }).last().click();
    await expect(page.locator("main tbody tr").filter({ hasText: "10.0.0.5" })).toHaveCount(1);
    await expect(page.locator("main tbody tr")).toHaveCount(3);
  });
});
