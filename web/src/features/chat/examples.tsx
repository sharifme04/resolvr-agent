"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import styles from "./examples.module.css";

const EXAMPLES = ["order", "broken", "policy", "person"] as const;

/** For a visitor who does not know what to ask. A choice can still be edited before sending. */
export function Examples({ onChoose }: { readonly onChoose: (words: string) => void }) {
  const text = useTranslations("chat");
  return (
    <div className={styles.examples}>
      <p>{text("empty")}</p>
      {EXAMPLES.map((example) => {
        const words = text(`examples.${example}`);
        return (
          <Button key={example} look="plain" onClick={() => onChoose(words)}>
            {words}
          </Button>
        );
      })}
    </div>
  );
}
