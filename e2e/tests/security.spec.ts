import { expect, test } from "@playwright/test";

// Personal mode: there is no sign-in, so the guards are the ones that stop other web pages and
// other hostnames from using the local app.

test("the app opens straight on the dashboard: no login, no sign-up, no sign-out", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Panel" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Cerrar sesión" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: /Iniciar sesión|Configuración inicial/ })).toHaveCount(0);
  const status = await (await page.request.get("/api/auth/status")).json();
  expect(status).toEqual({ setup_required: false, auth_required: false });
});

test("a write coming from another site is refused", async ({ request }) => {
  const forged = await request.post("/api/projects", {
    data: { name: "forged", start_date: "2026-01-01" },
    headers: { "Sec-Fetch-Site": "cross-site", Origin: "https://evil.example" },
  });
  expect(forged.status()).toBe(403);
  const mine = await request.post("/api/projects", {
    data: { name: "mine", start_date: "2026-01-01" },
    headers: { "Sec-Fetch-Site": "same-origin" },
  });
  expect(mine.status()).toBe(201);
});

test("sign-in endpoints do not exist", async ({ request }) => {
  const r = await request.post("/api/auth/login", { data: { username: "a", password: "b".repeat(12) } });
  expect(r.status()).toBe(404);
});

test("security headers are present on the app shell", async ({ request }) => {
  const r = await request.get("/");
  const csp = r.headers()["content-security-policy"];
  expect(csp).toContain("default-src 'self'");
  expect(csp).not.toContain("unsafe-inline");
  expect(r.headers()["x-content-type-options"]).toBe("nosniff");
});

test("a foreign Host header is rejected (DNS-rebinding guard)", async ({ request }) => {
  const r = await request.get("/api/health", { headers: { Host: "evil.example" } });
  expect(r.status()).toBe(400);
});
