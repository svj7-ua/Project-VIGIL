import { TOPICS } from "./topics";
import { TOOLS } from "./tools";
import type { L, ToolEntry, TopicEntry } from "./types";

export { TOOLS, TOPICS };
export type { L, ToolEntry, TopicEntry };

export const getTool = (id: string): ToolEntry | undefined => TOOLS.find((t) => t.id === id);
export const getTopic = (id: string): TopicEntry | undefined => TOPICS.find((t) => t.id === id);

const norm = (value: string) => value.toLowerCase().replace(/[^a-z0-9]/g, "");

/** The tool a free-text name refers to ("nmap", "Ncat", "enum4linux"…), if the knowledge base has it. */
export function findTool(name: string | null | undefined): ToolEntry | undefined {
  const wanted = norm(name ?? "");
  if (!wanted) return undefined;
  return TOOLS.find((t) => [t.id, t.name, ...(t.aliases ?? [])].some((n) => norm(n) === wanted));
}

/** A `related` entry: a tool id or `topic:<id>`. */
export function resolveRelated(ref: string): { kind: "tool"; entry: ToolEntry } | { kind: "topic"; entry: TopicEntry } | null {
  if (ref.startsWith("topic:")) {
    const entry = getTopic(ref.slice(6));
    return entry ? { kind: "topic", entry } : null;
  }
  const entry = getTool(ref);
  return entry ? { kind: "tool", entry } : null;
}
