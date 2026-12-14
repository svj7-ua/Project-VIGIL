import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Markdown } from "./Markdown";

describe("Markdown", () => {
  it("shows raw HTML as text and never creates elements from it", () => {
    const { container } = render(
      <Markdown>{'Hello <script>alert(1)</script> <img src=x onerror="alert(1)"> **bold**'}</Markdown>,
    );
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toContain("<script>alert(1)</script>");
    expect(screen.getByText("bold").tagName).toBe("STRONG");
  });

  it("drops javascript: URLs and hardens external links", () => {
    const { container } = render(
      <Markdown>{"[bad](javascript:alert(1)) and [good](https://example.com)"}</Markdown>,
    );
    const links = Array.from(container.querySelectorAll("a"));
    const bad = links.find((a) => a.textContent === "bad");
    expect(bad?.getAttribute("href") ?? "").not.toMatch(/javascript:/i);
    const good = links.find((a) => a.textContent === "good");
    expect(good?.getAttribute("rel")).toContain("noopener");
    expect(good?.getAttribute("target")).toBe("_blank");
  });
});

import { safeHttpUrl } from "../lib/format";

describe("safeHttpUrl", () => {
  it("accepts only http(s) URLs", () => {
    expect(safeHttpUrl("https://example.com/a")).toBe("https://example.com/a");
    expect(safeHttpUrl("javascript:alert(1)")).toBeNull();
    expect(safeHttpUrl("data:text/html,x")).toBeNull();
    expect(safeHttpUrl("CVE: see vendor")).toBeNull();
  });
});
