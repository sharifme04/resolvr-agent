import { getTranslations } from "next-intl/server";
import { isServerReady } from "@/lib/api/server-status";
import { ServerStatusLine } from "./server-status-line";

export async function ServerStatus() {
  const [text, isReady] = await Promise.all([getTranslations("server"), isServerReady()]);
  return (
    <ServerStatusLine label={text("label")} state={isReady ? "ready" : "unavailable"}>
      {text(isReady ? "ready" : "unavailable")}
    </ServerStatusLine>
  );
}
