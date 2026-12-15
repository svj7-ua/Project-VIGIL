import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../../components/ui/Button";
import {
  DEFAULT_APPEARANCE,
  MODES,
  PALETTES,
  PALETTE_SWATCH,
  TEXT_SIZES,
  loadAppearance,
  saveAppearance,
} from "../../lib/appearance";
import type { Appearance } from "../../lib/appearance";

function Choice({
  name,
  value,
  checked,
  onChange,
  children,
}: {
  name: string;
  value: string;
  checked: boolean;
  onChange: () => void;
  children: React.ReactNode;
}) {
  return (
    <label
      className={`flex cursor-pointer items-center gap-2 rounded border px-3 py-1.5 text-sm has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent ${
        checked ? "border-accent bg-accent-dim/40" : "border-border bg-surface-2 hover:border-accent"
      }`}
    >
      <input type="radio" name={name} value={value} checked={checked} onChange={onChange} className="sr-only" />
      {children}
    </label>
  );
}

/** Colour mode (light / dark / system), accent palette and text size. Saved in this browser. */
export function AppearanceSection() {
  const { t } = useTranslation("settings");
  const [appearance, setAppearance] = useState<Appearance>(loadAppearance);

  const update = (patch: Partial<Appearance>) => {
    const next = { ...appearance, ...patch };
    setAppearance(next);
    saveAppearance(next);
  };

  return (
    <section className="space-y-4 rounded-lg border border-border bg-surface p-4">
      <h2 className="font-semibold">{t("appearance.section")}</h2>

      <fieldset>
        <legend className="mb-2 text-sm font-medium">{t("appearance.mode")}</legend>
        <div className="flex flex-wrap gap-2">
          {MODES.map((m) => (
            <Choice key={m} name="mode" value={m} checked={appearance.mode === m} onChange={() => update({ mode: m })}>
              <span aria-hidden>{m === "light" ? "☀️" : m === "dark" ? "🌙" : "💻"}</span>
              {t(`appearance.modes.${m}`)}
            </Choice>
          ))}
        </div>
        <p className="mt-1 text-xs text-muted">{t("appearance.modeHint")}</p>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-sm font-medium">{t("appearance.palette")}</legend>
        <div className="flex flex-wrap gap-2">
          {PALETTES.map((p) => (
            <Choice key={p} name="palette" value={p} checked={appearance.palette === p} onChange={() => update({ palette: p })}>
              <span aria-hidden className="h-3.5 w-3.5 rounded-full" style={{ backgroundColor: PALETTE_SWATCH[p] }} />
              {t(`appearance.palettes.${p}`)}
            </Choice>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-sm font-medium">{t("appearance.textSize")}</legend>
        <div className="flex flex-wrap gap-2">
          {TEXT_SIZES.map((s) => (
            <Choice key={s} name="textSize" value={s} checked={appearance.textSize === s} onChange={() => update({ textSize: s })}>
              {t(`appearance.textSizes.${s}`)}
            </Choice>
          ))}
        </div>
      </fieldset>

      <div className="flex items-center gap-3 border-t border-border pt-3">
        <Button onClick={() => update(DEFAULT_APPEARANCE)}>{t("appearance.reset")}</Button>
        <span className="text-xs text-muted">{t("appearance.hint")}</span>
      </div>
    </section>
  );
}
