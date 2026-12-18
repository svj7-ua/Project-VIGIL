import { describe, expect, it } from "vitest";

import { extractPlaceholders, fillPlaceholders } from "../lib/placeholders";
import { suggest } from "./context";
import { findTool, getTool, resolveRelated, TOOLS, TOPICS } from "./index";

describe("knowledge base content", () => {
  it("has unique ids and every text in both languages", () => {
    expect(new Set(TOOLS.map((t) => t.id)).size).toBe(TOOLS.length);
    expect(new Set(TOPICS.map((t) => t.id)).size).toBe(TOPICS.length);
    const texts: unknown[] = [];
    const walk = (v: unknown) => {
      if (v && typeof v === "object") {
        const o = v as Record<string, unknown>;
        if ("en" in o && "es-ES" in o) texts.push(o);
        else Object.values(o).forEach(walk);
      }
    };
    walk(TOOLS);
    walk(TOPICS);
    expect(texts.length).toBeGreaterThan(100);
    for (const text of texts as Record<string, string>[]) {
      expect(text.en.trim()).not.toBe("");
      expect(text["es-ES"].trim()).not.toBe("");
    }
  });

  it("every tool is complete: commands with the seven parts, and valid references", () => {
    for (const tool of TOOLS) {
      expect(tool.commands.length, tool.id).toBeGreaterThan(0);
      expect(tool.references.length, tool.id).toBeGreaterThan(0);
      for (const c of tool.commands) {
        expect(c.syntax.trim(), `${tool.id}/${c.id}`).not.toBe("");
        expect(c.params.length, `${tool.id}/${c.id}`).toBeGreaterThan(0);
        expect(c.nextSteps.length, `${tool.id}/${c.id}`).toBeGreaterThan(0);
      }
      for (const r of [...tool.references, ...tool.commands.flatMap((c) => c.references ?? [])]) {
        expect(r.url, tool.id).toMatch(/^https:\/\//);
      }
    }
  });

  it("related entries and command ids resolve", () => {
    for (const entry of [...TOOLS, ...TOPICS]) {
      for (const ref of entry.related) expect(resolveRelated(ref), `${entry.id} -> ${ref}`).not.toBeNull();
    }
    for (const tool of TOOLS) {
      expect(new Set(tool.commands.map((c) => c.id)).size).toBe(tool.commands.length);
    }
  });

  it("finds tools by id, name and alias", () => {
    expect(findTool("Nmap")?.id).toBe("nmap");
    expect(findTool("ncat")?.id).toBe("netcat");
    expect(findTool("enum4linux")?.id).toBe("enum4linux-ng");
    expect(findTool("burp")).toBeUndefined();
    expect(getTool("nope")).toBeUndefined();
  });
});

describe("context suggestions", () => {
  it("HTTP suggests web tools", () => {
    const s = suggest({ service: "http", port: 80 });
    expect(s.tools).toEqual(expect.arrayContaining(["gobuster", "nikto", "nmap"]));
    expect(s.topics).toContain("web-enumeration");
  });
  it("SMB suggests SMB tools, also by port alone", () => {
    expect(suggest({ service: "microsoft-ds" }).tools).toContain("smbclient");
    expect(suggest({ port: 445 }).tools).toEqual(expect.arrayContaining(["smbclient", "enum4linux-ng"]));
  });
  it("a Linux host brings Linux privilege escalation references", () => {
    const s = suggest({ os: "Ubuntu Linux 22.04" });
    expect(s.tools).toContain("linpeas");
    expect(s.topics).toContain("linux-privesc");
  });
  it("a hash brings cracking tools", () => {
    expect(suggest({ hash: true }).tools).toEqual(expect.arrayContaining(["john", "hashcat"]));
  });
  it("suggests nothing without context and never repeats", () => {
    expect(suggest({})).toEqual({ tools: [], topics: [] });
    const s = suggest({ service: "http", port: 80, category: "scanning", vulnerability: true });
    expect(new Set(s.tools).size).toBe(s.tools.length);
    expect(new Set(s.topics).size).toBe(s.topics.length);
  });
});

describe("placeholders", () => {
  it("extracts and fills only known values", () => {
    const syntax = "nmap -p <PORT> <TARGET> -oX <FILE>";
    expect(extractPlaceholders(syntax)).toEqual(["PORT", "TARGET", "FILE"]);
    expect(fillPlaceholders(syntax, { PORT: "445", TARGET: "10.0.0.5", FILE: " " })).toBe(
      "nmap -p 445 10.0.0.5 -oX <FILE>",
    );
  });
  it("ignores redirections and spaces", () => {
    expect(extractPlaceholders("cat < in.txt > out.txt")).toEqual([]);
  });
});
