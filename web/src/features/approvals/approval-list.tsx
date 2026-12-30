"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { CardList } from "@/components/ui/card";
import { Loaded } from "@/components/ui/loaded";
import { approvalsQuery } from "@/lib/api/queries";
import { ApprovalCard } from "./approval-card";
import styles from "./approvals.module.css";

export function ApprovalList() {
  const text = useTranslations("approvals");
  const query = useQuery(approvalsQuery);
  return (
    <section className={styles.section}>
      <h2>{text("heading")}</h2>
      <Loaded query={query}>
        {({ items }) =>
          items.length === 0 ? (
            <p>{text("empty")}</p>
          ) : (
            <CardList>
              {items.map((approval) => (
                <ApprovalCard key={approval.id} approval={approval} />
              ))}
            </CardList>
          )
        }
      </Loaded>
    </section>
  );
}
