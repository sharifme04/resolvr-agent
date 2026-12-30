"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { ApiError } from "@/lib/api/client";
import styles from "./problem-note.module.css";

const NEEDS_NEW_SHOP = new Set(["SESSION_REQUIRED", "MESSAGE_LIMIT_REACHED"]);

/** Says in the reader's language what went wrong, and offers the way on. */
export function ProblemNote({ error }: { readonly error: unknown }) {
  const text = useTranslations();
  const code = error instanceof ApiError ? error.code : "UNKNOWN";
  const key = `problem.${code}` as "problem.UNKNOWN";
  return (
    <p className={styles.note} role="alert">
      {text(text.has(key) ? key : "problem.UNKNOWN")}{" "}
      {NEEDS_NEW_SHOP.has(code) && <Link href="/">{text("error.home")}</Link>}
    </p>
  );
}
