import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../../components/ui/Button";
import { FLAG_KEYS, NMAP_PRESETS } from "./nmapCommands";
import type { NmapStep } from "./nmapCommands";

function CopyButton({ text }: { text: string }) {
  const { t } = useTranslation("hosts");
  const [copied, setCopied] = useState(false);
  return (
    <Button
      onClick={() => {
        void navigator.clipboard?.writeText(text).then(() => {
          setCopied(true);
          window.setTimeout(() => setCopied(false), 1500);
        });
      }}
    >
      {copied ? t("nmap.help.copied") : t("nmap.help.copy")}
    </Button>
  );
}

function Step({ presetId, step }: { presetId: string; step: NmapStep }) {
  const { t } = useTranslation("hosts");
  const base = `nmap.help.presets.${presetId}.steps.${step.id}`;
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">{t(base)}</p>
      <div className="flex items-start gap-2">
        <pre className="min-w-0 flex-1 overflow-x-auto rounded border border-border bg-surface-2 px-2 py-1.5 font-mono text-xs">
          <code>{step.command}</code>
        </pre>
        <CopyButton text={step.command} />
      </div>
      <dl className="space-y-1 text-xs">
        {step.flags.map((flag) => (
          <div key={flag} className="grid grid-cols-[9rem_1fr] gap-2">
            <dt className="font-mono text-accent">{flag}</dt>
            <dd className="text-muted">{t(`nmap.help.flags.${FLAG_KEYS[flag]}`)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** Course commands to produce the XML, each explained flag by flag. Text only: nothing is run. */
export function NmapCommandsHelp() {
  const { t } = useTranslation("hosts");
  return (
    <section aria-label={t("nmap.help.title")} className="space-y-2">
      <h3 className="text-sm font-semibold">{t("nmap.help.title")}</h3>
      <p className="text-xs text-muted">{t("nmap.help.intro")}</p>
      <p className="text-xs text-sev-high">⚠ {t("nmap.help.warning")}</p>
      <div className="space-y-1.5">
        {NMAP_PRESETS.map((preset) => (
          <details key={preset.id} className="rounded border border-border px-2 py-1.5">
            <summary className="cursor-pointer text-sm font-medium">
              {t(`nmap.help.presets.${preset.id}.title`)}
            </summary>
            <div className="mt-2 space-y-3">
              <p className="text-xs text-muted">{t(`nmap.help.presets.${preset.id}.when`)}</p>
              {preset.steps.map((step) => (
                <Step key={step.id} presetId={preset.id} step={step} />
              ))}
              {t(`nmap.help.presets.${preset.id}.hint`, { defaultValue: "" }) && (
                <p className="text-xs">💡 {t(`nmap.help.presets.${preset.id}.hint`)}</p>
              )}
            </div>
          </details>
        ))}
      </div>
    </section>
  );
}
