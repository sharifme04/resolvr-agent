"use client";

import { useLocale, useTranslations } from "next-intl";
import { Card } from "@/components/ui/card";
import { StatusWord, type Tone } from "@/components/ui/status-word";
import type { Schemas } from "@/lib/api/client";
import { formatMoney } from "@/lib/format/money";
import styles from "./refund-list.module.css";

type Refund = Schemas["RefundView"];

const TONES: Record<Refund["status"], Tone> = {
  awaiting_approval: "attention",
  approved: "calm",
  rejected: "attention",
  sending: "calm",
  paid: "good",
  failed: "attention",
};

/** Read from the database, never from what the assistant wrote. */
export function RefundList({ refunds }: { readonly refunds: readonly Refund[] }) {
  const text = useTranslations("refund");
  const locale = useLocale();
  if (refunds.length === 0) return null;
  return (
    <Card>
      <h2>{text("heading")}</h2>
      <ul className={styles.list}>
        {refunds.map((refund) => (
          <li key={refund.id} className={styles.refund}>
            <span>{text("order", { number: refund.order_number })}</span>
            <span>{formatMoney(refund.amount_minor, refund.currency, locale)}</span>
            <StatusWord tone={TONES[refund.status]}>
              {text(`status.${refund.status}`)}
            </StatusWord>
          </li>
        ))}
      </ul>
    </Card>
  );
}
