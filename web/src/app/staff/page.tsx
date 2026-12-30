import { useTranslations } from "next-intl";
import { Page } from "@/components/ui/page";
import { Inbox } from "@/features/staff/inbox";

export default function InboxPage() {
  return (
    <Page heading={useTranslations("staff")("inbox")}>
      <Inbox />
    </Page>
  );
}
