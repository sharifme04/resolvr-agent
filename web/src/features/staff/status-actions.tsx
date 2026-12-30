"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ProblemNote } from "@/components/ui/problem-note";
import { changeStatus } from "@/lib/api/actions";
import type { Schemas } from "@/lib/api/client";
import { conversationQuery, inboxQuery } from "@/lib/api/queries";
import styles from "./staff.module.css";

type Status = Schemas["ConversationStatus"];

const ACTIONS: Record<
  Status,
  readonly { readonly to: Status; readonly key: "takeOver" | "giveBack" | "close" }[]
> = {
  with_agent: [
    { to: "with_staff", key: "takeOver" },
    { to: "closed", key: "close" },
  ],
  with_staff: [
    { to: "with_agent", key: "giveBack" },
    { to: "closed", key: "close" },
  ],
  closed: [],
};

interface StatusActionsProps {
  readonly conversationId: string;
  readonly status: Status;
}

export function StatusActions({ conversationId, status }: StatusActionsProps) {
  const text = useTranslations("staff");
  const queries = useQueryClient();
  const change = useMutation({
    mutationFn: (wanted: Status) => changeStatus(conversationId, wanted),
    // Also after a "no": someone else may have changed the conversation.
    onSettled: () =>
      Promise.all([
        queries.invalidateQueries({
          queryKey: conversationQuery(conversationId).queryKey,
        }),
        queries.invalidateQueries({ queryKey: inboxQuery.queryKey }),
      ]),
  });
  return (
    <div className={styles.row}>
      {ACTIONS[status].map(({ to, key }) => (
        <Button
          key={key}
          look="plain"
          disabled={change.isPending}
          onClick={() => change.mutate(to)}
        >
          {text(key)}
        </Button>
      ))}
      {change.isError && <ProblemNote error={change.error} />}
    </div>
  );
}
