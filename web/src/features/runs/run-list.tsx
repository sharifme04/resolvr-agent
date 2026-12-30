"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { CardList } from "@/components/ui/card";
import { Loaded } from "@/components/ui/loaded";
import { runsQuery } from "@/lib/api/queries";
import { RunCard } from "./run-card";
import styles from "./runs.module.css";

export function RunList({ conversationId }: { readonly conversationId: string }) {
  const text = useTranslations("runs");
  const query = useQuery(runsQuery(conversationId));
  return (
    <section className={styles.section}>
      <h2>{text("heading")}</h2>
      <Loaded query={query}>
        {({ items }) =>
          items.length === 0 ? (
            <p>{text("empty")}</p>
          ) : (
            <CardList>
              {items.map((run) => (
                <RunCard key={run.id} run={run} />
              ))}
            </CardList>
          )
        }
      </Loaded>
    </section>
  );
}
