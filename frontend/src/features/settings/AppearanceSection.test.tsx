import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { loadAppearance } from "../../lib/appearance";
import { renderWithProviders } from "../../test-utils";
import { AppearanceSection } from "./AppearanceSection";

const store = new Map<string, string>();
const storage = {
  getItem: (k: string) => store.get(k) ?? null,
  setItem: (k: string, v: string) => void store.set(k, v),
};

afterEach(() => vi.unstubAllGlobals());

beforeEach(async () => {
  store.clear();
  vi.stubGlobal("localStorage", storage);
  document.documentElement.removeAttribute("data-mode");
  document.documentElement.removeAttribute("data-palette");
  await setLocale("es-ES");
});

describe("AppearanceSection", () => {
  it("switches day/night mode, theme and text size, and remembers them", async () => {
    renderWithProviders(<AppearanceSection />);
    const user = userEvent.setup();
    await user.click(screen.getByLabelText(/Día/));
    expect(document.documentElement.dataset.mode).toBe("light");
    await user.click(screen.getByLabelText(/Océano/));
    expect(document.documentElement.dataset.palette).toBe("ocean");
    await user.click(screen.getByLabelText("Grande"));
    expect(document.documentElement.style.fontSize).toBe("115%");
    expect(loadAppearance()).toEqual({ mode: "light", palette: "ocean", textSize: "large" });
  });

  it("resets to the defaults", async () => {
    renderWithProviders(<AppearanceSection />);
    const user = userEvent.setup();
    await user.click(screen.getByLabelText(/Día/));
    await user.click(screen.getByRole("button", { name: "Restablecer" }));
    expect(document.documentElement.dataset.mode).toBe("dark");
    expect(loadAppearance()).toEqual({ mode: "dark", palette: "vigil", textSize: "normal" });
  });

  it("ignores a corrupted stored value", () => {
    store.set("vigil.appearance", '{"mode":"neon","palette":5}');
    expect(loadAppearance()).toEqual({ mode: "dark", palette: "vigil", textSize: "normal" });
  });
});
