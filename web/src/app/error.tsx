"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { MessagePage } from "@/components/ui/message-page";

export default function ErrorPage({ reset }: { readonly reset: () => void }) {
  const text = useTranslations("error");
  return (
    <MessagePage heading={text("heading")}>
      <Button onClick={reset}>{text("retry")}</Button>
    </MessagePage>
  );
}
