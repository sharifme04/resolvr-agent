import { describe, expect, it } from "vitest";
import bn from "../../messages/bn.json";
import de from "../../messages/de.json";
import en from "../../messages/en.json";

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
  it.each([
    ["German", de],
    ["Bangla", bn],
  ])("have the same keys in %s as in English", (_, messages) => {
    expect(keys(messages)).toEqual(keys(en));
  });

  it("are never empty", () => {
    const blank = [en, de, bn].flatMap((messages) =>
      entries(messages).filter(([, value]) => !value.trim()),
    );
    expect(blank).toEqual([]);
  });
});
