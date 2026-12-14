import { afterEach, describe, expect, it, vi } from "vitest";

import { resources } from "../i18n";
import { ApiError, api, errorKey } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("turns an error body into an ApiError with the backend code", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
        json: async () => ({ error: { code: "error.not_found", params: {} } }),
      }),
    );
    await expect(api("/x")).rejects.toMatchObject({ code: "error.not_found", status: 404 });
  });

  it("maps a network failure to error.network", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fail")));
    await expect(api("/x")).rejects.toMatchObject({ code: "error.network" });
  });

  it("handles 204 No Content without throwing", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 204 }));
    await expect(api("/x")).resolves.toBeUndefined();
  });

  it("keeps caller headers given as a Headers object", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    vi.stubGlobal("fetch", fetchMock);
    await api("/x", { headers: new Headers({ "X-CSRF-Token": "abc" }) });
    const sent = fetchMock.mock.calls[0][1].headers as Headers;
    expect(sent.get("X-CSRF-Token")).toBe("abc");
    expect(sent.get("Accept")).toBe("application/json");
  });

  it("errorKey falls back to the generic key for non-API errors", () => {
    expect(errorKey(new Error("boom"))).toBe("error.internal");
    expect(errorKey(new ApiError("error.forbidden", 403))).toBe("error.forbidden");
  });
});

describe("error codes", () => {
  it("every backend error code has a translation in both languages", () => {
    // Keep in sync with backend/app/core/errors.py (_HTTP_CODES, DomainError subclasses).
    const codes = [
      "error.bad_request", "error.unauthorized", "error.forbidden", "error.not_found",
      "error.method_not_allowed", "error.conflict", "error.payload_too_large",
      "error.rate_limited", "error.validation", "error.http", "error.internal", "error.network",
    ];
    for (const locale of ["es-ES", "en"] as const) {
      const errors = resources[locale].errors as Record<string, string>;
      for (const code of codes) expect(errors[code]?.trim(), `${locale}:${code}`).toBeTruthy();
    }
  });
});

describe("CSRF and 401 handling", () => {
  it("sends the CSRF cookie in X-CSRF-Token on writes but not on reads", async () => {
    document.cookie = "vigil_csrf=tok123";
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    vi.stubGlobal("fetch", fetchMock);
    const { send } = await import("./api");
    await send("POST", "/x", { a: 1 });
    await api("/y");
    expect((fetchMock.mock.calls[0][1].headers as Headers).get("X-CSRF-Token")).toBe("tok123");
    expect((fetchMock.mock.calls[1][1].headers as Headers).get("X-CSRF-Token")).toBeNull();
    document.cookie = "vigil_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
  });

  it("notifies the unauthorized handler on 401 outside /auth", async () => {
    const { setUnauthorizedHandler } = await import("./api");
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: false, status: 401, json: async () => ({ error: { code: "auth.required" } }) }),
    );
    await expect(api("/projects")).rejects.toMatchObject({ code: "auth.required" });
    await expect(api("/auth/login")).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalledTimes(1);
    setUnauthorizedHandler(null);
  });
});

describe("upload", () => {
  it("sends FormData without forcing a Content-Type (the browser adds the boundary)", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 201, json: async () => ({}) });
    vi.stubGlobal("fetch", fetchMock);
    const { upload } = await import("./api");
    const form = new FormData();
    form.set("title", "x");
    await upload("/up", form);
    const init = fetchMock.mock.calls[0][1];
    expect(init.body).toBe(form);
    expect((init.headers as Headers).has("Content-Type")).toBe(false);
  });
});
