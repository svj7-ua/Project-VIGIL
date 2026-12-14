/**
 * Minimal API client. The backend returns stable error codes (never prose);
 * `ApiError.code` is translated in the `errors` i18n namespace.
 */
export class ApiError extends Error {
  constructor(
    public readonly code: string,
    public readonly status: number,
    public readonly params: Record<string, unknown> = {},
  ) {
    super(code);
  }
}

/** i18n key for an error; unknown codes fall back to the generic message instead of the raw code. */
export function errorKey(error: unknown): string {
  return error instanceof ApiError ? error.code : "error.internal";
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Accept")) headers.set("Accept", "application/json");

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
    throw new ApiError(body?.error?.code ?? "error.http", response.status, body?.error?.params);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export interface Health {
  status: "ok";
  version: string;
  database: "ok";
}

export const getHealth = () => api<Health>("/health");
