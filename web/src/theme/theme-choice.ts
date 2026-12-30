export const THEME_CHOICES = ["system", "light", "dark"] as const;
export type ThemeChoice = (typeof THEME_CHOICES)[number];

export const THEME_COOKIE = "theme";

export function themeChoice(saved: string | undefined): ThemeChoice {
  return THEME_CHOICES.find((choice) => choice === saved) ?? "system";
}
