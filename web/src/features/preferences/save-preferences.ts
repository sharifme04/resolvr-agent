"use server";

import { cookies } from "next/headers";
import { isLocale, LOCALE_COOKIE } from "@/i18n/locales";
import { THEME_COOKIE, themeChoice } from "@/theme/theme-choice";

const ONE_YEAR_SECONDS = 365 * 24 * 60 * 60;
const COOKIE_OPTIONS = {
  httpOnly: true,
  maxAge: ONE_YEAR_SECONDS,
  path: "/",
  sameSite: "lax",
} as const;

export async function saveLocale(value: string): Promise<void> {
  if (!isLocale(value)) return;
  (await cookies()).set(LOCALE_COOKIE, value, COOKIE_OPTIONS);
}

export async function saveTheme(value: string): Promise<void> {
  (await cookies()).set(THEME_COOKIE, themeChoice(value), COOKIE_OPTIONS);
}
