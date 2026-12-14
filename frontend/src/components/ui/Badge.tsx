import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

export type Tone = "neutral" | "accent" | "good" | "warn" | "bad" | "info" | "crit" | "high";

const TONES: Record<Tone, string> = {
  neutral: "border-border text-muted",
  accent: "border-accent/50 bg-accent-dim/40 text-accent",
  good: "border-accent/50 bg-accent-dim/40 text-accent",
  warn: "border-sev-medium/50 bg-sev-medium/10 text-sev-medium",
  bad: "border-sev-critical/50 bg-sev-critical/10 text-sev-critical",
  info: "border-sev-low/50 bg-sev-low/10 text-sev-low",
  crit: "border-sev-critical/60 bg-sev-critical/15 text-sev-critical font-semibold",
  high: "border-sev-high/50 bg-sev-high/10 text-sev-high",
};

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={`inline-block whitespace-nowrap rounded border px-1.5 py-0.5 text-xs ${TONES[tone]}`}>
      {children}
    </span>
  );
}

const ENUM_TONES: Record<string, Record<string, Tone>> = {
  projectStatus: { planning: "info", active: "good", completed: "neutral", archived: "neutral" },
  hostStatus: { up: "good", down: "bad", unknown: "neutral" },
  portState: { open: "good", closed: "neutral", filtered: "warn", unknown: "neutral" },
  protocol: { tcp: "info", udp: "info" },
  severity: { critical: "crit", high: "high", medium: "warn", low: "info", info: "neutral" },
  vulnerabilityStatus: { open: "bad", confirmed: "bad", accepted_risk: "warn", remediated: "good", false_positive: "neutral" },
  findingStatus: { draft: "neutral", open: "bad", confirmed: "bad", accepted_risk: "warn", remediated: "good", false_positive: "neutral" },
};

/** Badge for a backend enum code, translated from the `enums` namespace. */
export function EnumBadge({ kind, value }: { kind: keyof typeof ENUM_TONES | string; value: string }) {
  const { t } = useTranslation("enums");
  return <Badge tone={ENUM_TONES[kind]?.[value] ?? "neutral"}>{t(`${kind}.${value}`, { defaultValue: value })}</Badge>;
}
