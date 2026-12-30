"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Card } from "@/components/ui/card";
import { inboxQuery } from "@/lib/api/queries";

/** Lets staff help at once, without reading the whole conversation first. */
export function HandoverNote({ conversationId }: { readonly conversationId: string }) {
  const text = useTranslations("staff");
  const inbox = useQuery(inboxQuery);
  const entry = inbox.data?.items.find(({ id }) => id === conversationId);
  if (entry?.status !== "with_staff" || !entry.handover_reason) return null;
  return (
    <Card>
      <h2>{text("handover")}</h2>
      <p>{text(`reason.${entry.handover_reason}`)}</p>
      {entry.handover_summary && <p>{entry.handover_summary}</p>}
    </Card>
  );
}
