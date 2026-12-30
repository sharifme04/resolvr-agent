import { describe, expect, it } from "vitest";
import bn from "../messages/bn.json";
import en from "../messages/en.json";

type MessageTree = { readonly [key: string]: string | MessageTree };

function entries(tree: MessageTree, prefix = ""): [string, string][] {
  return Object.entries(tree).flatMap(([key, value]) =>
    typeof value === "string"
      ? [[prefix + key, value] as [string, string]]
      : entries(value, `${prefix}${key}.`),
  );
}

function keys(tree: MessageTree): string[] {
  return entries(tree)
    .map(([key]) => key)
    .sort();
}

describe("translations", () => {
  it("have the same keys in every language", () => {
    expect(keys(bn)).toEqual(keys(en));
  });

  it("are never empty", () => {
    const blank = [...entries(en), ...entries(bn)].filter(([, value]) => !value.trim());
    expect(blank).toEqual([]);
  });
});
