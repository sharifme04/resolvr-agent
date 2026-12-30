"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { Schemas } from "@/lib/api/client";
import { listenToConversation } from "@/lib/api/live-events";
import { approvalsQuery, conversationQuery, runsQuery } from "@/lib/api/queries";

export interface LiveAnswer {
  /** What the assistant is writing right now. Not stored yet, so it may still change. */
  readonly draft: string;
  readonly toolName: string | null;
}

const NOTHING: LiveAnswer = { draft: "", toolName: null };

/** Follows the stream, and reads the conversation again whenever something was stored. */
export function useLiveAnswer(conversationId: string): LiveAnswer {
  const queries = useQueryClient();
  const [answer, setAnswer] = useState(NOTHING);

  useEffect(() => {
    const query = conversationQuery(conversationId);
    const refresh = async () => {
      const before = answerCount(queries.getQueryData(query.queryKey));
      await queries.invalidateQueries({ queryKey: query.queryKey });
      const now = queries.getQueryData(query.queryKey);
      // The draft goes only when the stored answer can take its place.
      if (!now?.is_agent_working || answerCount(now) > before) setAnswer(NOTHING);
      void queries.invalidateQueries({ queryKey: runsQuery(conversationId).queryKey });
      void queries.invalidateQueries({ queryKey: approvalsQuery.queryKey });
    };
    return listenToConversation(conversationId, {
      onThinking: () => setAnswer(NOTHING),
      onText: (text) =>
        setAnswer((current) => ({ draft: current.draft + text, toolName: null })),
      onTool: (toolName) => setAnswer({ draft: "", toolName }),
      onChanged: () => void refresh(),
    });
  }, [conversationId, queries]);

  return answer;
}

function answerCount(conversation: Schemas["ConversationView"] | undefined): number {
  return conversation?.messages.filter(({ author }) => author === "agent").length ?? 0;
}
