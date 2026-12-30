"use client";

import { useTranslations } from "next-intl";
import styles from "./message-list.module.css";
import type { LiveAnswer } from "./use-live-answer";

const SOURCE_MARK = /\s*\[[a-z-]+(?:\/[a-z-]*)?\]?(?=\s|[.,;!?।]|$)/g;

/** The stored answer shows its sources apart, so the marks in the text are hidden here too. */
export function withoutSourceMarks(draft: string): string {
  return draft.replace(SOURCE_MARK, "");
}

export function LiveAnswerLine({ answer }: { readonly answer: LiveAnswer }) {
  const text = useTranslations("chat.working");
  const key = answer.toolName ?? (answer.draft ? "writing" : "thinking");
  return (
    <div className={styles.live}>
      <p role="status" className={styles.working}>
        {text(text.has(key as "thinking") ? (key as "thinking") : "thinking")}
      </p>
      {/* Hidden from screen readers: they hear the finished message once, not every word. */}
      {answer.draft && (
        <p aria-hidden className={styles.body}>
          {withoutSourceMarks(answer.draft)}
        </p>
      )}
    </div>
  );
}
