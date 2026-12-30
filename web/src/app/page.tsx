import { useTranslations } from "next-intl";
import { Suspense } from "react";
import { MessagePage } from "@/components/ui/message-page";
import { ServerStatus } from "@/features/start/server-status";
import { ServerStatusLine } from "@/features/start/server-status-line";

export default function StartPage() {
  const start = useTranslations("start");
  const server = useTranslations("server");
  const checking = (
    <ServerStatusLine label={server("label")} state="checking">
      {server("checking")}
    </ServerStatusLine>
  );
  return (
    <MessagePage heading={start("heading")}>
      <p>{start("introduction")}</p>
      <p>{start("stage")}</p>
      <Suspense fallback={checking}>
        <ServerStatus />
      </Suspense>
    </MessagePage>
  );
}
