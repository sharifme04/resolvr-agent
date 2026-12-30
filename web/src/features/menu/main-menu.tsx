"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import styles from "./main-menu.module.css";

const ENTRIES = [
  { href: "/", key: "start" },
  { href: "/staff", key: "inbox" },
  { href: "/staff/approvals", key: "approvals" },
  { href: "/staff/numbers", key: "numbers" },
] as const;

export function MainMenu() {
  const text = useTranslations("nav");
  const path = usePathname();
  return (
    <nav aria-label={text("label")} className={styles.menu}>
      {ENTRIES.map(({ href, key }) => (
        <Link key={href} href={href} aria-current={path === href ? "page" : undefined}>
          {text(key)}
        </Link>
      ))}
    </nav>
  );
}
