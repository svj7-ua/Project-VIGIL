import { describe, expect, it } from "vitest";

import { resources } from "./index";

type Tree = { [key: string]: string | Tree };

function flatten(tree: Tree, prefix = ""): string[] {
  return Object.entries(tree).flatMap(([key, value]) =>
    typeof value === "string" ? [`${prefix}${key}`] : flatten(value, `${prefix}${key}.`),
  );
}

describe("i18n resources", () => {
  const namespaces = Object.keys(resources["es-ES"]) as (keyof typeof resources["es-ES"])[];

  it("es-ES and en define the same namespaces", () => {
    expect(Object.keys(resources.en).sort()).toEqual(Object.keys(resources["es-ES"]).sort());
  });

  it.each(namespaces)("namespace %s has identical keys in es-ES and en", (ns) => {
    const es = flatten(resources["es-ES"][ns] as Tree).sort();
    const en = flatten(resources.en[ns] as Tree).sort();
    expect(en).toEqual(es);
  });

  it("no translation is empty", () => {
    for (const locale of ["es-ES", "en"] as const) {
      for (const ns of namespaces) {
        const json = JSON.stringify(resources[locale][ns]);
        expect(json).not.toContain('""');
      }
    }
  });
});
