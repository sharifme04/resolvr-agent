"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { type KeyboardEvent, useId, useRef } from "react";
import { Button } from "@/components/ui/button";
import { ProblemNote } from "@/components/ui/problem-note";
import { type MessageSide, sendMessage } from "@/lib/api/actions";
import { conversationQuery } from "@/lib/api/queries";
import styles from "./composer.module.css";

const MESSAGE_MAX_CHARS = 4_000;

interface ComposerProps {
  readonly conversationId: string;
  readonly side: MessageSide;
  readonly draft: string;
  readonly onDraft: (draft: string) => void;
}

export function Composer({ conversationId, side, draft, onDraft }: ComposerProps) {
  const text = useTranslations("chat");
  const id = useId();
  const send = useSend(conversationId, side, () => onDraft(""));
  const submit = () => {
    if (draft.trim() && !send.isPending) send.mutate(draft);
  };
  const submitOnEnter = (event: KeyboardEvent) => {
    // While a word is being composed (for example in Bangla), Enter belongs to the keyboard.
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    submit();
  };
  return (
    <form action={submit} className={styles.composer}>
      <label htmlFor={id}>{text(side === "customer" ? "write" : "writeStaff")}</label>
      <textarea
        id={id}
        rows={2}
        maxLength={MESSAGE_MAX_CHARS}
        value={draft}
        readOnly={send.isPending}
        onChange={(event) => onDraft(event.target.value)}
        onKeyDown={submitOnEnter}
      />
      <Button type="submit" disabled={!draft.trim() || send.isPending}>
        {text(send.isPending ? "sending" : "send")}
      </Button>
      {send.isError && <ProblemNote error={send.error} />}
    </form>
  );
}

function useSend(conversationId: string, side: MessageSide, onSent: () => void) {
  const queries = useQueryClient();
  const attempt = useRef({ id: "", body: "" });
  return useMutation({
    mutationFn: (body: string) => {
      // Sending the same words again after an error is the same message, not a second one.
      if (attempt.current.body !== body)
        attempt.current = { id: crypto.randomUUID(), body };
      return sendMessage(side, conversationId, attempt.current);
    },
    onSuccess: async () => {
      attempt.current = { id: "", body: "" };
      onSent();
      await queries.invalidateQueries({
        queryKey: conversationQuery(conversationId).queryKey,
      });
    },
  });
}
