import type { Locale } from "../i18n";
import type { JournalCategory } from "../lib/types";

/** Text in every supported language. Commands and flags are language-neutral and stay plain strings. */
export type L = Record<Locale, string>;
export const l = (en: string, es: string): L => ({ en, "es-ES": es });

export type Phase = Exclude<JournalCategory, "other">;

export interface Ref {
  label: string;
  url: string;
}

export interface Param {
  /** Flag or argument exactly as typed, e.g. `-sV`. */
  flag: string;
  text: L;
}

/** One command, documented with the seven-part structure the help panel shows. */
export interface ToolCommand {
  id: string;
  title: L;
  /** May contain `<PLACEHOLDERS>`. */
  syntax: string;
  purpose: L;
  params: Param[];
  expectedOutput: L;
  interpretation: L;
  nextSteps: L[];
  references?: Ref[];
}

/** To add a tool: create `tools/<id>.ts`, export a `ToolEntry` and list it in `tools/index.ts`. */
export interface ToolEntry {
  id: string;
  name: string;
  /** Other names people use for it (matched against the journal's free-text tool field). */
  aliases?: string[];
  summary: L;
  description: L;
  purpose: L;
  phases: Phase[];
  useCases: L[];
  commands: ToolCommand[];
  references: Ref[];
  /** Tool ids and `topic:<id>` entries. */
  related: string[];
}

export interface TopicSection {
  heading: L;
  items: L[];
}

/** A methodology note (not a tool). */
export interface TopicEntry {
  id: string;
  title: L;
  summary: L;
  phases: Phase[];
  sections: TopicSection[];
  references: Ref[];
  related: string[];
}
