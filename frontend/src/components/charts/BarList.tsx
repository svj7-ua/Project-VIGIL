import { Link } from "react-router-dom";

export type BarTone = "critical" | "high" | "medium" | "low" | "info" | "accent";

// Static class names so Tailwind can see them. Bars are SVG rects: SVG attributes are not
// inline styles, so the strict CSP (no 'unsafe-inline' styles) is respected.
const FILL: Record<BarTone, string> = {
  critical: "fill-sev-critical",
  high: "fill-sev-high",
  medium: "fill-sev-medium",
  low: "fill-sev-low",
  info: "fill-sev-info",
  accent: "fill-accent",
};

export interface BarItem {
  key: string;
  label: string;
  value: number;
  tone?: BarTone;
  /** Opens a list already filtered by this bar. */
  to?: string;
}

/** Horizontal bars with the numbers always visible (the chart never relies on colour alone). */
export function BarList({ items, ariaLabel, emptyText }: { items: BarItem[]; ariaLabel: string; emptyText: string }) {
  const max = Math.max(1, ...items.map((i) => i.value));
  const total = items.reduce((sum, i) => sum + i.value, 0);
  if (total === 0) return <p className="text-sm text-muted">{emptyText}</p>;
  return (
    <ul aria-label={ariaLabel} className="space-y-1.5">
      {items.map((i) => {
        const label = <span className="w-32 shrink-0 truncate text-xs text-muted">{i.label}</span>;
        const width = i.value === 0 ? 0 : Math.max(2, Math.round((i.value / max) * 100));
        return (
          <li key={i.key} className="flex items-center gap-2" data-testid="bar-row">
            {i.to ? (
              <Link to={i.to} className="flex flex-1 items-center gap-2 hover:text-accent">
                {label}
                <Bar width={width} tone={i.tone ?? "accent"} />
                <span className="w-8 text-right text-xs tabular-nums">{i.value}</span>
              </Link>
            ) : (
              <>
                {label}
                <Bar width={width} tone={i.tone ?? "accent"} />
                <span className="w-8 text-right text-xs tabular-nums">{i.value}</span>
              </>
            )}
          </li>
        );
      })}
    </ul>
  );
}

function Bar({ width, tone }: { width: number; tone: BarTone }) {
  return (
    <svg className="h-3 flex-1" viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">
      <rect width="100" height="10" rx="1" className="fill-surface-2" />
      <rect width={width} height="10" rx="1" className={FILL[tone]} />
    </svg>
  );
}
