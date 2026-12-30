import { cookies, headers } from "next/headers";
import { getRequestConfig } from "next-intl/server";
import bn from "../../messages/bn.json";
import de from "../../messages/de.json";
import en from "../../messages/en.json";
import { formats } from "./formats";
import { LOCALE_COOKIE, preferredLocale } from "./locales";

const SHOP_TIME_ZONE = "Asia/Dhaka";
const MESSAGES = { en, de, bn };

export default getRequestConfig(async () => {
  const [cookieStore, headerStore] = await Promise.all([cookies(), headers()]);
  const locale = preferredLocale(
    cookieStore.get(LOCALE_COOKIE)?.value,
    headerStore.get("accept-language"),
  );
  // Times are shown in the shop's own time zone, for the visitor and for its staff alike.
  return { locale, messages: MESSAGES[locale], formats, timeZone: SHOP_TIME_ZONE };
});
