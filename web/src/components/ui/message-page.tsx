import type { ReactNode } from "react";
import styles from "./message-page.module.css";

interface MessagePageProps {
  readonly heading: string;
  readonly children: ReactNode;
}

/** A page that says one thing and offers one way on. */
export function MessagePage({ heading, children }: MessagePageProps) {
  return (
    <main className={styles.page}>
      <h1>{heading}</h1>
      {children}
    </main>
  );
}
