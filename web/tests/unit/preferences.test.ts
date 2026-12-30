import { describe, expect, it } from "vitest";
import { preferredLocale } from "@/i18n/locales";
import { themeChoice } from "@/theme/theme-choice";

describe("preferredLocale", () => {
  it("puts the saved choice before the browser's language", () => {
    expect(preferredLocale("en", "bn-BD,bn;q=0.9")).toBe("en");
  });

  it("uses the browser's first supported language", () => {
    expect(preferredLocale(undefined, "fr-FR,bn-BD;q=0.8,en;q=0.5")).toBe("bn");
    expect(preferredLocale(undefined, "de-AT,en;q=0.5")).toBe("de");
  });

  it("falls back to English", () => {
    expect(preferredLocale("xx", "fr-FR")).toBe("en");
    expect(preferredLocale(undefined, null)).toBe("en");
  });
});

describe("themeChoice", () => {
  it("keeps a known choice and ignores anything else", () => {
    expect(themeChoice("dark")).toBe("dark");
    expect(themeChoice("purple")).toBe("system");
    expect(themeChoice(undefined)).toBe("system");
  });
});
