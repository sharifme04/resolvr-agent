"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useFormatter, useTranslations } from "next-intl";
import { Card, CardList } from "@/components/ui/card";
import { Loaded } from "@/components/ui/loaded";
import { StatusWord } from "@/components/ui/status-word";
import type { Schemas } from "@/lib/api/client";
import { inboxQuery } from "@/lib/api/queries";
import styles from "./staff.module.css";
import { STATUS_TONES } from "./status-tones";

export function Inbox() {
  const text = useTranslations("staff");
  const query = useQuery(inboxQuery);
  return (
    <Loaded query={query}>
      {({ items }) =>
        items.length === 0 ? (
          <p>{text("empty")}</p>
        ) : (
          <CardList>
            {items.map((entry) => (
              <InboxRow key={entry.id} entry={entry} />
            ))}
          </CardList>
        )
      }
    </Loaded>
  );
}

function InboxRow({ entry }: { readonly entry: Schemas["InboxEntryView"] }) {
  const text = useTranslations("staff");
  const format = useFormatter();
  const lastAt = new Date(entry.last_message_at);
  return (
    <li>
      <Card>
        <div className={styles.row}>
          <Link href={`/staff/${entry.id}`}>{entry.customer_name}</Link>
          <StatusWord tone={STATUS_TONES[entry.status]}>
            {text(`status.${entry.status}`)}
          </StatusWord>
          <time dateTime={entry.last_message_at} className={styles.muted}>
            {format.dateTime(lastAt, { dateStyle: "medium", timeStyle: "short" })}
          </time>
        </div>
        <p className={styles.preview}>{entry.last_message}</p>
        {entry.status === "with_staff" && entry.handover_summary && (
          <p className={styles.muted}>{entry.handover_summary}</p>
        )}
      </Card>
    </li>
  );
}
