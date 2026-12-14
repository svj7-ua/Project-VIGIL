import { renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { setLocale } from "../i18n";
import { ApiError } from "./api";
import { useErrorText } from "./errors";

describe("useErrorText", () => {
  beforeEach(async () => {
    await setLocale("es-ES");
  });

  it("translates dotted backend codes in Spanish and English", async () => {
    const { result, rerender } = renderHook(() => useErrorText());
    expect(result.current(new ApiError("host.duplicate", 409))).toBe(
      "Ya existe un host con esa dirección y hostname.",
    );
    await setLocale("en");
    rerender();
    expect(result.current(new ApiError("host.duplicate", 409))).toBe(
      "A host with that address and hostname already exists.",
    );
  });

  it("falls back to a generic message for unknown codes, never the raw code", () => {
    const { result } = renderHook(() => useErrorText());
    const text = result.current(new ApiError("totally.unknown", 500));
    expect(text).toBe("Error de comunicación con el servidor.");
  });
});
