import i18n from "../i18n";

/** Locale-aware formatting: es-ES -> "14/12/2026", "7,5"; en -> "14/12/2026" (en-GB), "7.5". */
const intlLocale = () => (i18n.language === "en" ? "en-GB" : "es-ES");

const DATE_ONLY = /^(\d{4})-(\d{2})-(\d{2})$/;

/**
 * Parses an API value. Date-only strings ("2026-01-01") are calendar dates, not instants:
 * building them with `new Date(str)` would read them as UTC midnight and show the previous
 * day west of UTC, so they are built from their parts in local time instead.
 */
function toDate(value: Date | string): Date | null {
  let date: Date;
  if (typeof value === "string") {
    const m = DATE_ONLY.exec(value);
    date = m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : new Date(value);
  } else {
    date = value;
  }
  return Number.isNaN(date.getTime()) ? null : date;
}

/** Invalid input renders as an em dash instead of throwing a RangeError in the UI. */
const EMPTY = "—";

export const formatDate = (value: Date | string) => {
  const date = toDate(value);
  return date ? new Intl.DateTimeFormat(intlLocale(), { dateStyle: "short" }).format(date) : EMPTY;
};

export const formatDateTime = (value: Date | string) => {
  const date = toDate(value);
  return date
    ? new Intl.DateTimeFormat(intlLocale(), { dateStyle: "short", timeStyle: "short" }).format(date)
    : EMPTY;
};

export const formatNumber = (value: number, options?: Intl.NumberFormatOptions) =>
  new Intl.NumberFormat(intlLocale(), options).format(value);

/** A reference is rendered as a link only when it is a real http(s) URL; otherwise as text. */
export function safeHttpUrl(value: string): string | null {
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}
