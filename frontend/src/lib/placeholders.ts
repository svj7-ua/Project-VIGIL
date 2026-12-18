/** Placeholders in a command look like `<TARGET>`: a name without spaces between angle brackets. */
const PLACEHOLDER = /<([A-Za-z][A-Za-z0-9_-]{0,63})>/g;

/** Distinct placeholder names, in order of first appearance. */
export function extractPlaceholders(syntax: string): string[] {
  const seen = new Set<string>();
  for (const match of syntax.matchAll(PLACEHOLDER)) seen.add(match[1]);
  return [...seen];
}

/** Replaces the placeholders that have a non-empty value; the others stay as they are. */
export function fillPlaceholders(syntax: string, values: Record<string, string>): string {
  return syntax.replace(PLACEHOLDER, (whole, name: string) => {
    const value = values[name]?.trim();
    return value ? value : whole;
  });
}
