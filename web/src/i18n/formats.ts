import type { Formats } from "next-intl";

export const formats = {
  number: {
    // One answer costs a few cents or less, so two decimals would often show zero.
    dollars: {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 4,
    },
  },
} satisfies Formats;
