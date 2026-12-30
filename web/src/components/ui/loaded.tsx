"use client";

import type { UseQueryResult } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Button } from "./button";
import { ProblemNote } from "./problem-note";

interface LoadedProps<Result> {
  readonly query: UseQueryResult<Result>;
  readonly children: (result: Result) => ReactNode;
}

/** Shows a result, or that it is loading, or what went wrong. */
export function Loaded<Result>({ query, children }: LoadedProps<Result>) {
  const text = useTranslations("problem");
  // A failed refresh keeps what is on the screen: old numbers are better than none.
  if (query.data !== undefined) return children(query.data);
  if (query.isPending) return <p role="status">{text("loading")}</p>;
  return (
    <>
      <ProblemNote error={query.error} />
      <Button look="plain" onClick={() => void query.refetch()}>
        {text("retry")}
      </Button>
    </>
  );
}
