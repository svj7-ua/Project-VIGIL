/**
 * API client. The backend returns stable error codes (never prose); `ApiError.code` is
 * translated in the `errors` i18n namespace (see `lib/errors.ts`).
 */
export interface FieldError {
  loc: string[];
  type: string;
}

export class ApiError extends Error {
  constructor(
    public readonly code: string,
    public readonly status: number,
    public readonly params: Record<string, unknown> = {},
  ) {
    super(code);
  }

  /** Per-field validation errors reported by the backend (`error.validation`). */
  get fields(): FieldError[] {
    const fields = this.params.fields;
    return Array.isArray(fields) ? (fields as FieldError[]) : [];
  }
}

/** i18n key for an error; unknown codes fall back to the generic message instead of the raw code. */
export function errorKey(error: unknown): string {
  return error instanceof ApiError ? error.code : "error.internal";
}

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
const CSRF_COOKIE = "vigil_csrf";

/** Called when an authenticated request comes back 401 (session expired or revoked). */
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

function csrfToken(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${CSRF_COOKIE}=([^;]+)`));
  return match ? decodeURIComponent(match[1]) : null;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (!headers.has("Accept")) headers.set("Accept", "application/json");
  if (!SAFE_METHODS.has(method)) {
    const token = csrfToken();
    if (token && !headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", token);
  }

  let response: Response;
  try {
    response = await fetch(`/api${path}`, { credentials: "same-origin", ...init, headers });
  } catch {
    throw new ApiError("error.network", 0);
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      error?: { code?: string; params?: Record<string, unknown> };
    } | null;
    // Login, setup and the status/me probes answer 401 as part of normal flows: not a lost session.
    const probe = ["/auth/login", "/auth/setup", "/auth/status"].includes(path) || (path === "/auth/me" && method === "GET");
    if (response.status === 401 && !probe) onUnauthorized?.();
    throw new ApiError(body?.error?.code ?? "error.http", response.status, body?.error?.params);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

type Body = Record<string, unknown> | unknown[];

export function send<T = void>(
  method: "POST" | "PATCH" | "PUT" | "DELETE",
  path: string,
  body?: Body,
): Promise<T> {
  return api<T>(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/** Multipart upload. The browser sets the Content-Type (with the boundary) itself. */
export function upload<T>(path: string, form: FormData): Promise<T> {
  return api<T>(path, { method: "POST", body: form });
}

/** Builds a query string, skipping empty values. */
export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export interface Health {
  status: "ok";
  version: string;
  database: "ok";
}

export const getHealth = () => api<Health>("/health");
