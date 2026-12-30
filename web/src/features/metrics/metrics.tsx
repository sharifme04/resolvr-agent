"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Loaded } from "@/components/ui/loaded";
import type { Schemas } from "@/lib/api/client";
import { metricsQuery } from "@/lib/api/queries";
import styles from "./metrics.module.css";

export function Metrics() {
  const query = useQuery(metricsQuery);
  return <Loaded query={query}>{(metrics) => <MetricTable metrics={metrics} />}</Loaded>;
}

function MetricTable({ metrics }: { readonly metrics: Schemas["MetricsView"] }) {
  const text = useTranslations("numbers");
  const format = useFormatter();
  const { conversations, cost_usd: cost, median_run_seconds: seconds } = metrics;
  const share = (count: number) =>
    conversations === 0
      ? text("none")
      : `${format.number(count)} (${format.number(count / conversations, { style: "percent" })})`;
  const rows = [
    ["conversations", format.number(conversations)],
    ["resolved", share(metrics.resolved_by_agent)],
    ["handedOver", share(metrics.handed_over)],
    [
      "cost",
      conversations ? format.number(cost / conversations, "dollars") : text("none"),
    ],
    [
      "time",
      seconds === null
        ? text("none")
        : format.number(seconds, {
            style: "unit",
            unit: "second",
            maximumFractionDigits: 1,
          }),
    ],
  ] as const;
  return (
    <dl className={styles.metrics}>
      {rows.map(([key, value]) => (
        <div key={key} className={styles.metric}>
          <dt>{text(key)}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
