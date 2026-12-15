/**
 * Appearance preferences (colour mode, accent palette, text size). They are personal to this
 * browser, stored in localStorage and applied as attributes on <html> (the colours themselves are
 * CSS variables in styles/index.css), so they take effect instantly and before the first paint.
 */
export const MODES = ["system", "light", "dark"] as const;
export const PALETTES = ["vigil", "ocean", "violet", "amber", "rose"] as const;
export const TEXT_SIZES = ["small", "normal", "large"] as const;

export type Mode = (typeof MODES)[number];
export type Palette = (typeof PALETTES)[number];
export type TextSize = (typeof TEXT_SIZES)[number];

export interface Appearance {
  mode: Mode;
  palette: Palette;
  textSize: TextSize;
}

export const DEFAULT_APPEARANCE: Appearance = { mode: "dark", palette: "vigil", textSize: "normal" };

/** Swatch colours for the palette picker (dark-mode accent). */
export const PALETTE_SWATCH: Record<Palette, string> = {
  vigil: "#2dd4a7",
  ocean: "#4aa8ff",
  violet: "#a78bfa",
  amber: "#f5b841",
  rose: "#f472b6",
};

const KEY = "vigil.appearance";
const SIZE_PERCENT: Record<TextSize, string> = { small: "90%", normal: "100%", large: "115%" };

function pick<T extends string>(value: unknown, allowed: readonly T[], fallback: T): T {
  return allowed.includes(value as T) ? (value as T) : fallback;
}

export function loadAppearance(): Appearance {
  try {
    const raw = JSON.parse(globalThis.localStorage?.getItem(KEY) ?? "{}") as Partial<Appearance>;
    return {
      mode: pick(raw.mode, MODES, DEFAULT_APPEARANCE.mode),
      palette: pick(raw.palette, PALETTES, DEFAULT_APPEARANCE.palette),
      textSize: pick(raw.textSize, TEXT_SIZES, DEFAULT_APPEARANCE.textSize),
    };
  } catch {
    return DEFAULT_APPEARANCE;
  }
}

function prefersLight(): boolean {
  return typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: light)").matches;
}

/** Apply to the page. "system" follows the operating system and is re-applied when it changes. */
export function applyAppearance(appearance: Appearance): void {
  const root = document.documentElement;
  const resolved = appearance.mode === "system" ? (prefersLight() ? "light" : "dark") : appearance.mode;
  root.dataset.mode = resolved;
  root.dataset.palette = appearance.palette;
  root.style.fontSize = SIZE_PERCENT[appearance.textSize];
}

export function saveAppearance(appearance: Appearance): void {
  try {
    globalThis.localStorage?.setItem(KEY, JSON.stringify(appearance));
  } catch {
    /* private mode: the choice still applies until the page is closed */
  }
  applyAppearance(appearance);
}

/** Apply the stored preferences now and follow the operating system while the mode is "system". */
export function initAppearance(): void {
  applyAppearance(loadAppearance());
  if (typeof matchMedia === "function") {
    matchMedia("(prefers-color-scheme: light)").addEventListener?.("change", () => {
      const current = loadAppearance();
      if (current.mode === "system") applyAppearance(current);
    });
  }
}
