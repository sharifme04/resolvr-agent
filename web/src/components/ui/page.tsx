import type { ReactNode } from "react";
import styles from "./page.module.css";

interface PageProps {
  readonly heading: string;
  readonly children: ReactNode;
}

export function Page({ heading, children }: PageProps) {
  return (
    <main className={styles.page}>
      <h1>{heading}</h1>
      {children}
    </main>
  );
}
