"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Loaded } from "@/components/ui/loaded";
import { ApprovalList } from "@/features/approvals/approval-list";
import { RunList } from "@/features/runs/run-list";
import type { Schemas } from "@/lib/api/client";
import { conversationQuery } from "@/lib/api/queries";
import { Composer } from "./composer";
import styles from "./customer-chat.module.css";
import { Examples } from "./examples";
import { LiveAnswerLine } from "./live-answer-line";
import { MessageList } from "./message-list";
import { RefundList } from "./refund-list";
import { useLiveAnswer } from "./use-live-answer";

export function CustomerChat({ conversationId }: { readonly conversationId: string }) {
  const query = useQuery(conversationQuery(conversationId));
  return (
    <Loaded query={query}>
      {(conversation) => (
        <div className={styles.columns}>
          <Chat conversation={conversation} />
          {/* Only on a wide screen: what staff see, next to what the customer sees. */}
          <aside className={styles.behind}>
            <ApprovalList />
            <RunList conversationId={conversationId} />
          </aside>
        </div>
      )}
    </Loaded>
  );
}

function Chat({ conversation }: { readonly conversation: Schemas["ConversationView"] }) {
  const text = useTranslations("chat");
  const answer = useLiveAnswer(conversation.id);
  const [draft, setDraft] = useState("");
  return (
    <main className={styles.chat}>
      <h1>{text("heading", { name: conversation.customer_name })}</h1>
      <MessageList messages={conversation.messages} side="customer" />
      {conversation.messages.length === 0 && <Examples onChoose={setDraft} />}
      {conversation.is_agent_working && <LiveAnswerLine answer={answer} />}
      <RefundList refunds={conversation.refunds} />
      {conversation.status === "closed" ? (
        <p>{text("closed")}</p>
      ) : (
        <Composer
          conversationId={conversation.id}
          side="customer"
          draft={draft}
          onDraft={setDraft}
        />
      )}
    </main>
  );
}
