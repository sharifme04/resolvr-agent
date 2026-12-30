"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Loaded } from "@/components/ui/loaded";
import { Page } from "@/components/ui/page";
import { StatusWord } from "@/components/ui/status-word";
import { Composer } from "@/features/chat/composer";
import { LiveAnswerLine } from "@/features/chat/live-answer-line";
import { MessageList } from "@/features/chat/message-list";
import { RefundList } from "@/features/chat/refund-list";
import { useLiveAnswer } from "@/features/chat/use-live-answer";
import { RunList } from "@/features/runs/run-list";
import type { Schemas } from "@/lib/api/client";
import { conversationQuery } from "@/lib/api/queries";
import { HandoverNote } from "./handover-note";
import { StatusActions } from "./status-actions";
import { STATUS_TONES } from "./status-tones";

type Conversation = Schemas["ConversationView"];

export function StaffConversation({
  conversationId,
}: {
  readonly conversationId: string;
}) {
  const query = useQuery(conversationQuery(conversationId));
  return (
    <Loaded query={query}>
      {(conversation) => <Opened conversation={conversation} />}
    </Loaded>
  );
}

function Opened({ conversation }: { readonly conversation: Conversation }) {
  const text = useTranslations("staff");
  const answer = useLiveAnswer(conversation.id);
  const { id, status } = conversation;
  return (
    <Page heading={conversation.customer_name}>
      <StatusWord tone={STATUS_TONES[status]}>{text(`status.${status}`)}</StatusWord>
      <HandoverNote conversationId={id} />
      <MessageList messages={conversation.messages} side="staff" />
      {conversation.is_agent_working && <LiveAnswerLine answer={answer} />}
      <RefundList refunds={conversation.refunds} />
      <StaffAnswer conversation={conversation} />
      <StatusActions conversationId={id} status={status} />
      <RunList conversationId={id} />
    </Page>
  );
}

function StaffAnswer({ conversation }: { readonly conversation: Conversation }) {
  const text = useTranslations("chat");
  const [draft, setDraft] = useState("");
  if (conversation.status === "closed") return <p>{text("closed")}</p>;
  if (conversation.status === "with_agent") return <p>{text("takeOverFirst")}</p>;
  return (
    <Composer
      conversationId={conversation.id}
      side="staff"
      draft={draft}
      onDraft={setDraft}
    />
  );
}
