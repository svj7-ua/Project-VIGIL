// Starts the real backend on an empty, temporary data directory and serves frontend/dist.
// Playwright runs this as its webServer; it is never pointed at your real data.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const backend = join(root, "backend");
const port = process.env.VIGIL_E2E_PORT ?? "8765";
const venvPython = [join(backend, ".venv", "Scripts", "python.exe"), join(backend, ".venv", "bin", "python")].find(existsSync);
const python = process.env.VIGIL_PYTHON ?? venvPython ?? "python";

if (!existsSync(join(root, "frontend", "dist", "index.html"))) {
  console.error("frontend/dist is missing: run `npm run build` in frontend/ first.");
  process.exit(1);
}

const dataDir = mkdtempSync(join(tmpdir(), "vigil-e2e-"));
const env = {
  ...process.env,
  VIGIL_DATA_DIR: dataDir,
  // Never inherit a real database from the shell or from <repo>/.env.
  VIGIL_DATABASE_URL: `sqlite:///${join(dataDir, "vigil.db").replaceAll("\\", "/")}`,
  VIGIL_MAX_UPLOAD_MB: "25",
  VIGIL_AUTH_ENABLED: "false",
  VIGIL_ENVIRONMENT: "development",
  VIGIL_SECRET_KEY: "",
  VIGIL_ALLOWED_HOSTS: '["127.0.0.1","localhost"]',
};

const migrate = spawnSync(python, ["-m", "alembic", "upgrade", "head"], { cwd: backend, env, stdio: "inherit" });
if (migrate.status !== 0) process.exit(migrate.status ?? 1);

const server = spawn(python, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", port], {
  cwd: backend,
  env,
  stdio: "inherit",
});

function cleanup() {
  try {
    rmSync(dataDir, { recursive: true, force: true });
  } catch {
    /* best effort: it is a temp dir */
  }
}
process.on("exit", cleanup);
function stop() {
  server.kill();
  setTimeout(() => process.exit(0), 500);
}
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
server.on("exit", (code) => process.exit(code ?? 0));
