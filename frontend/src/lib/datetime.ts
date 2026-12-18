const pad = (n: number) => String(n).padStart(2, "0");

/** Value for `<input type="datetime-local">` (local time, minute precision). */
export function toLocalInput(value: string | Date): string {
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "";
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** ISO instant (with offset, as the API requires) from a datetime-local value. */
export function fromLocalInput(value: string): string {
  return new Date(value).toISOString();
}

/** Start or end of a local calendar day (`YYYY-MM-DD` from `<input type="date">`) as an ISO instant. */
export function dayBoundary(value: string, end: boolean): string | undefined {
  if (!value) return undefined;
  const d = new Date(`${value}T${end ? "23:59:59.999" : "00:00:00"}`);
  return Number.isNaN(d.getTime()) ? undefined : d.toISOString();
}

/** Splits "a, b ,c" into trimmed, non-empty tags. */
export function parseTags(value: string): string[] {
  return value
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean);
}
