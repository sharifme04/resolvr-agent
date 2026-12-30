import type en from "../../messages/en.json";
import type { formats } from "./formats";
import type { Locale } from "./locales";

// Makes an unknown translation key a type error.
declare module "next-intl" {
  interface AppConfig {
    Locale: Locale;
    Messages: typeof en;
    Formats: typeof formats;
  }
}
