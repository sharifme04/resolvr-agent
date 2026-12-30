"use client";

import { useFormatter, useTranslations } from "next-intl";
import type { Schemas } from "@/lib/api/client";
import styles from "./message-list.module.css";

type Message = Schemas["MessageView"];

interface MessageListProps {
  readonly messages: readonly Message[];
  /** Whose screen this is: their own messages stand on the right. */
  readonly side: "customer" | "staff";
}

export function MessageList({ messages, side }: MessageListProps) {
  const text = useTranslations("chat");
  return (
    <div role="log" aria-label={text("messages")}>
      <ol className={styles.list}>
        {messages.map((message) => (
          <MessageRow
            key={message.id}
            message={message}
            isOwn={(message.author === "customer") === (side === "customer")}
          />
        ))}
      </ol>
    </div>
  );
}

function MessageRow({
  message,
  isOwn,
}: {
  readonly message: Message;
  readonly isOwn: boolean;
}) {
  const text = useTranslations("chat");
  const format = useFormatter();
  const isNews = message.author === "system";
  return (
    <li className={isNews ? styles.news : isOwn ? styles.own : styles.other}>
      <p className={styles.author}>
        {text(`author.${message.author}`)}{" "}
        <time dateTime={message.sent_at}>
          {format.dateTime(new Date(message.sent_at), { timeStyle: "short" })}
        </time>
      </p>
      <p className={styles.body}>{message.body}</p>
      {message.sources.length > 0 && <Sources sources={message.sources} />}
    </li>
  );
}

function Sources({ sources }: { readonly sources: Message["sources"] }) {
  const text = useTranslations("chat");
  return (
    <p className={styles.sources}>
      {text("sources")}:{" "}
      {sources.map(({ title, heading }) => `${title}, ${heading}`).join("; ")}
    </p>
  );
}
