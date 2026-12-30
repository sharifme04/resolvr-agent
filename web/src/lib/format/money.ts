import type { Locale } from "@/i18n/locales";

const MINOR_UNITS = 100;

/** Amounts arrive in the smallest unit (paisa, cent), so no sum is ever rounded. */
export function formatMoney(
  amountMinor: number,
  currency: string,
  locale: Locale,
): string {
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    currencyDisplay: "narrowSymbol",
  }).format(amountMinor / MINOR_UNITS);
}
