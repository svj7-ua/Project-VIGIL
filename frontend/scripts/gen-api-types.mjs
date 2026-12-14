// Regenerates src/lib/api-types.ts from the backend's OpenAPI schema.
// Run from frontend/: npm run api:types   (needs backend/.venv with the dev dependencies)
import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const backend = resolve(import.meta.dirname, "../../backend");
const python = [
  join(backend, ".venv", "Scripts", "python.exe"), // Windows
  join(backend, ".venv", "bin", "python"), // macOS / Linux
].find(existsSync);
if (!python) throw new Error("backend/.venv not found: create it first (see README).");

const dir = mkdtempSync(join(tmpdir(), "vigil-openapi-"));
const schema = join(dir, "openapi.json");
try {
  execFileSync(python, ["scripts/dump_openapi.py", schema], { cwd: backend, stdio: "inherit" });
  execFileSync(
    process.execPath,
    [
      resolve(import.meta.dirname, "../node_modules/openapi-typescript/bin/cli.js"),
      schema,
      "-o",
      resolve(import.meta.dirname, "../src/lib/api-types.ts"),
    ],
    { stdio: "inherit" },
  );
} finally {
  rmSync(dir, { recursive: true, force: true });
}
