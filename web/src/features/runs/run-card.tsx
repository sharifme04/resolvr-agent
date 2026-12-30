"use client";

import { useFormatter, useTranslations } from "next-intl";
import { Card } from "@/components/ui/card";
import { StatusWord, type Tone } from "@/components/ui/status-word";
import type { Schemas } from "@/lib/api/client";
import styles from "./runs.module.css";

type Run = Schemas["RunView"];
type Step = Schemas["StepView"];

const TONES: Record<Run["status"], Tone> = {
  queued: "calm",
  running: "calm",
  succeeded: "good",
  handed_over: "attention",
  failed: "attention",
};
const MS_PER_SECOND = 1_000;

export function RunCard({ run }: { readonly run: Run }) {
  const text = useTranslations("runs");
  return (
    <li>
      <Card>
        <StatusWord tone={TONES[run.status]}>{text(`status.${run.status}`)}</StatusWord>
        {run.model && <p className={styles.model}>{run.model}</p>}
        {run.steps.length > 0 && <StepTable steps={run.steps} />}
      </Card>
    </li>
  );
}

function StepTable({ steps }: { readonly steps: readonly Step[] }) {
  const text = useTranslations("runs");
  return (
    // Focusable, so that a keyboard can scroll it on a narrow screen.
    <div
      className={styles.scroll}
      role="region"
      aria-label={text("heading")}
      tabIndex={0}
    >
      <table className={styles.steps}>
        <thead>
          <tr>
            <th scope="col">{text("step")}</th>
            <th scope="col">{text("result")}</th>
            <th scope="col">{text("time")}</th>
            <th scope="col">{text("tokens")}</th>
            <th scope="col">{text("cost")}</th>
          </tr>
        </thead>
        <tbody>
          {steps.map((step, index) => (
            <StepRow key={index} step={step} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function StepRow({ step }: { readonly step: Step }) {
  const text = useTranslations("runs");
  const format = useFormatter();
  const seconds = format.number(step.duration_ms / MS_PER_SECOND, {
    style: "unit",
    unit: "second",
    maximumFractionDigits: 1,
  });
  const isModel = step.kind === "model";
  return (
    <tr>
      <td>{step.tool_name ?? text("model")}</td>
      <td>{step.outcome}</td>
      <td>{seconds}</td>
      <td>{isModel && format.number(step.input_tokens + step.output_tokens)}</td>
      <td>{isModel && format.number(step.cost_usd, "dollars")}</td>
    </tr>
  );
}
