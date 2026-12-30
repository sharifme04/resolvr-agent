import type { ReactNode } from "react";
import styles from "./server-status-line.module.css";

interface ServerStatusLineProps {
  readonly label: string;
  readonly state: "checking" | "ready" | "unavailable";
  readonly children: ReactNode;
}

export function ServerStatusLine({ label, state, children }: ServerStatusLineProps) {
  return (
    <p className={styles.line} role="status">
      <span className={styles.label}>{label}</span>
      <span className={styles[state]}>{children}</span>
    </p>
  );
}
