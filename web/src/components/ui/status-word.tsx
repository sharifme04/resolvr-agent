import styles from "./status-word.module.css";

export type Tone = "calm" | "good" | "attention";

interface StatusWordProps {
  readonly tone: Tone;
  readonly children: string;
}

/** A status is always a word; the colour only helps to find it. */
export function StatusWord({ tone, children }: StatusWordProps) {
  return <span className={styles[tone]}>{children}</span>;
}
