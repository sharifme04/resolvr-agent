"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ProblemNote } from "@/components/ui/problem-note";
import { openShop } from "@/lib/api/actions";
import { customersQuery } from "@/lib/api/queries";
import { CustomerChoice } from "./customer-choice";

export function DemoShop() {
  const text = useTranslations("start");
  const queries = useQueryClient();
  const customers = useQuery(customersQuery);
  const open = useMutation({
    mutationFn: openShop,
    // Everything on the screen belonged to the old shop.
    onSuccess: () => queries.resetQueries(),
  });
  const isOpen = customers.data !== undefined;
  return (
    <>
      {customers.data && <CustomerChoice customers={customers.data.items} />}
      <p>{text("privacy")}</p>
      <Button
        look={isOpen ? "plain" : "primary"}
        disabled={open.isPending}
        onClick={() => open.mutate()}
      >
        {text(isOpen ? "openAgain" : "open")}
      </Button>
      {open.isError && <ProblemNote error={open.error} />}
    </>
  );
}
