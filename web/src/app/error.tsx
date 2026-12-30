"use client";

import { useTranslations } from "next-intl";
import { MessagePage } from "@/components/ui/message-page";

export default function ErrorPage({ reset }: { readonly reset: () => void }) {
  const text = useTranslations("error");
  return (
    <MessagePage heading={text("heading")}>
      <button type="button" onClick={reset}>
        {text("retry")}
      </button>
    </MessagePage>
  );
}
