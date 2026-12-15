import { expect, test } from "@playwright/test";

test.describe.serial("archive, appearance and PDF report", () => {
  test("a project to work with", async ({ page }) => {
    await page.goto("/projects");
    await page.getByRole("button", { name: "Nuevo proyecto" }).click();
    const d = page.getByRole("dialog");
    await d.getByLabel("Nombre", { exact: true }).fill("Proyecto de archivo");
    await d.getByRole("button", { name: "Guardar" }).click();
    await expect(page.locator("main").getByText("Proyecto de archivo").first()).toBeVisible();
  });

  test("an archived project is read-only until it is unarchived", async ({ page }) => {
    await page.goto("/projects");
    const row = page.locator("main tbody tr").filter({ hasText: "Proyecto de archivo" });
    await row.getByRole("button", { name: "Archivar" }).click();
    await expect(row.getByRole("button", { name: "Desarchivar" })).toBeVisible();
    await expect(row.getByRole("button", { name: "Editar" })).toHaveCount(0);

    const use = row.getByRole("button", { name: "Usar este proyecto" });
    if (await use.count()) await use.click(); // otherwise it is already the active project
    await page.goto("/hosts");
    await expect(page.getByText(/es de solo lectura/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Importar Nmap" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Nuevo host" })).toHaveCount(0);

    await page.getByRole("button", { name: /Desarchivar \(vuelve a/ }).click();
    await expect(page.getByText(/es de solo lectura/)).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Nuevo host" })).toBeVisible();
  });

  test("day/night mode and theme apply at once and survive a reload", async ({ page }) => {
    await page.goto("/settings");
    await page.getByLabel(/Día/).check({ force: true });
    await page.getByLabel(/Violeta/).check({ force: true });
    await expect(page.locator("html")).toHaveAttribute("data-mode", "light");
    await expect(page.locator("html")).toHaveAttribute("data-palette", "violet");
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-mode", "light");
    await page.getByRole("button", { name: "Restablecer" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-mode", "dark");
  });

  test("the PDF report downloads as a real PDF", async ({ page }) => {
    const projects = (await (await page.request.get("/api/projects")).json()) as { id: string; name: string }[];
    const id = projects.find((p) => p.name === "Proyecto de archivo")!.id;
    const res = await page.request.get(`/api/projects/${id}/report.pdf?lang=es-ES`);
    expect(res.status()).toBe(200);
    expect(res.headers()["content-type"]).toBe("application/pdf");
    const body = await res.body();
    expect(body.subarray(0, 5).toString()).toBe("%PDF-");
  });
});
