"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ProblemNote } from "@/components/ui/problem-note";
import { StatusWord } from "@/components/ui/status-word";
import { decideApproval } from "@/lib/api/actions";
import type { Schemas } from "@/lib/api/client";
import { approvalsQuery } from "@/lib/api/queries";
import { formatMoney } from "@/lib/format/money";
import styles from "./approvals.module.css";

type Approval = Schemas["ApprovalView"];

export function ApprovalCard({ approval }: { readonly approval: Approval }) {
  const text = useTranslations("approvals");
  const refund = useTranslations("refund");
  const format = useFormatter();
  const locale = useLocale();
  return (
    <li>
      <Card>
        <h3 className={styles.title}>
          {approval.customer_name},{" "}
          {formatMoney(approval.amount_minor, approval.currency, locale)}
        </h3>
        <StatusWord tone="attention">{text(`cause.${approval.cause}`)}</StatusWord>
        <p>{refund("order", { number: approval.order_number })}</p>
        <ul className={styles.lines}>
          {approval.lines.map((line, index) => (
            <li key={index}>
              {format.number(line.quantity)} × {line.title},{" "}
              {formatMoney(line.amount_minor, approval.currency, locale)}
            </li>
          ))}
        </ul>
        <p>
          {text("reason")}: {approval.reason}
        </p>
        <Decision approvalId={approval.id} />
      </Card>
    </li>
  );
}

function Decision({ approvalId }: { readonly approvalId: string }) {
  const text = useTranslations("approvals");
  const queries = useQueryClient();
  const decide = useMutation({
    mutationFn: (decision: Schemas["Decision"]) => decideApproval(approvalId, decision),
    onSuccess: () => queries.invalidateQueries({ queryKey: approvalsQuery.queryKey }),
  });
  const isDone = decide.isPending || decide.isSuccess;
  return (
    <div className={styles.decision}>
      <Button disabled={isDone} onClick={() => decide.mutate("approve")}>
        {text("approve")}
      </Button>
      <Button look="plain" disabled={isDone} onClick={() => decide.mutate("reject")}>
        {text("reject")}
      </Button>
      {decide.isError && <ProblemNote error={decide.error} />}
    </div>
  );
}
