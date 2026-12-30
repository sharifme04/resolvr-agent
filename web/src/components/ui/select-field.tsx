"use client";

import { useId, useTransition } from "react";
import styles from "./select-field.module.css";

export interface SelectOption {
  readonly value: string;
  readonly label: string;
  /** Set when the label is in another language than the page. */
  readonly lang?: string;
}

interface SelectFieldProps {
  readonly label: string;
  readonly value: string;
  readonly options: readonly SelectOption[];
  readonly onSelect: (value: string) => Promise<void>;
}

export function SelectField({ label, value, options, onSelect }: SelectFieldProps) {
  const id = useId();
  const [isSaving, startSaving] = useTransition();
  return (
    <div className={styles.field}>
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        value={value}
        aria-busy={isSaving}
        onChange={(event) => {
          const selected = event.target.value;
          startSaving(() => onSelect(selected));
        }}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value} lang={option.lang}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}
