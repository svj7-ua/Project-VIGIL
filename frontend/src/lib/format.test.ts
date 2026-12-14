import { beforeEach, describe, expect, it } from "vitest";

import { setLocale } from "../i18n";
import { formatDate, formatNumber } from "./format";

describe("formatters", () => {
  beforeEach(async () => {
    await setLocale("es-ES");
  });

  it("date-only strings keep their calendar day (no timezone shift)", () => {
    expect(formatDate("2026-01-01")).toBe("1/1/26");
    expect(formatDate("2026-12-31")).toBe("31/12/26");
  });

  it("invalid dates render a dash instead of throwing", () => {
    expect(formatDate("not-a-date")).toBe("—");
  });

  it("numbers follow the active locale", async () => {
    expect(formatNumber(7.5)).toBe("7,5");
    await setLocale("en");
    expect(formatNumber(7.5)).toBe("7.5");
  });
});
