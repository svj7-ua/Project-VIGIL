import { expect, test } from "@playwright/test";

// Runs after main-flow (file order, one worker): the instance already has its admin.

test("without a session the API refuses and the app only shows the login", async ({ page, request }) => {
  const anonymous = await request.get("/api/projects");
  expect(anonymous.status()).toBe(401);

  await page.goto("/projects");
  await expect(page.getByRole("heading", { name: "Iniciar sesión" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Navegación principal" })).toHaveCount(0);
});

test("a cross-site style request without the CSRF header is refused", async ({ page, request }) => {
  await page.goto("/");
  await page.getByLabel("Usuario").fill("tester");
  await page.getByLabel("Contraseña", { exact: true }).fill("e2e-test-password-1234");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.getByRole("heading", { name: "Panel" })).toBeVisible();

  const cookies = await page.context().cookies();
  const session = cookies.find((c) => c.name === "vigil_session")!;
  expect(session.httpOnly).toBe(true);
  expect(session.sameSite).toBe("Strict");

  // Same cookies, but no X-CSRF-Token: a forged form post from another site looks like this.
  const forged = await page.request.post("/api/projects", { data: { name: "forged" } });
  expect(forged.status()).toBe(403);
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
