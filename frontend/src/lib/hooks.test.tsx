import { renderHook } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { useInitialParam } from "./hooks";

const at = (url: string) => ({ wrapper: ({ children }: { children: React.ReactNode }) => <MemoryRouter initialEntries={[url]}>{children}</MemoryRouter> });

describe("useInitialParam", () => {
  it("reads a filter from the URL and ignores values that are not allowed", () => {
    const allowed = ["high", "low"] as const;
    expect(renderHook(() => useInitialParam("severity", allowed), at("/v?severity=high")).result.current).toBe("high");
    expect(renderHook(() => useInitialParam("severity", allowed), at("/v?severity=<script>")).result.current).toBe("");
    expect(renderHook(() => useInitialParam("q"), at("/v?q=ssh")).result.current).toBe("ssh");
    expect(renderHook(() => useInitialParam("q"), at("/v")).result.current).toBe("");
  });
});
