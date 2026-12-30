import type { Metadata } from "next";
import { cookies } from "next/headers";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { MainMenu } from "@/features/menu/main-menu";
import { PreferencesBar } from "@/features/preferences/preferences-bar";
import "@/theme/tokens.css";
import "@/theme/base.css";
import { THEME_COOKIE, themeChoice } from "@/theme/theme-choice";
import { appFont } from "./fonts";
import styles from "./layout.module.css";
import { Providers } from "./providers";

export async function generateMetadata(): Promise<Metadata> {
  const text = await getTranslations("app");
  return { title: text("name"), description: text("description") };
}

export default async function RootLayout({ children }: { readonly children: ReactNode }) {
  const [locale, text, cookieStore] = await Promise.all([
    getLocale(),
    getTranslations("app"),
    cookies(),
  ]);
  const theme = themeChoice(cookieStore.get(THEME_COOKIE)?.value);
  return (
    <html lang={locale} data-theme={theme} className={appFont.variable}>
      <body>
        <NextIntlClientProvider>
          <header className={styles.header}>
            <span className={styles.name}>{text("name")}</span>
            <MainMenu />
            <PreferencesBar theme={theme} />
          </header>
          <Providers>{children}</Providers>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
