import { defineConfig } from "@playwright/test";

const PORT = process.env.VIGIL_E2E_PORT ?? "8765";

export default defineConfig({
  testDir: "./tests",
  // One backend, one database: tests share it and run in file order.
  workers: 1,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    locale: "es-ES",
    trace: "retain-on-failure",
    acceptDownloads: true,
  },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
  webServer: {
    command: "node start-server.mjs",
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: { VIGIL_E2E_PORT: PORT },
  },
});
