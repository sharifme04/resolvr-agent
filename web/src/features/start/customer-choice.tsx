"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ProblemNote } from "@/components/ui/problem-note";
import { LOCALE_NAMES } from "@/i18n/locales";
import { startConversation } from "@/lib/api/actions";
import type { Schemas } from "@/lib/api/client";
import styles from "./customer-choice.module.css";

interface CustomerChoiceProps {
  readonly customers: readonly Schemas["CustomerView"][];
}

export function CustomerChoice({ customers }: CustomerChoiceProps) {
  const text = useTranslations("start");
  const router = useRouter();
  const start = useMutation({
    mutationFn: startConversation,
    onSuccess: ({ id }) => router.push(`/chat/${id}`),
  });
  return (
    <section className={styles.choice}>
      <h2>{text("choose")}</h2>
      <ul className={styles.customers}>
        {customers.map(({ id, name, language }) => (
          <li key={id}>
            <Button
              look="plain"
              disabled={start.isPending}
              onClick={() => start.mutate(id)}
            >
              {name} ({LOCALE_NAMES[language]})
            </Button>
          </li>
        ))}
      </ul>
      {start.isError && <ProblemNote error={start.error} />}
      <p>{text("both")}</p>
    </section>
  );
}
