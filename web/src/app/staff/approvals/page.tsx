import { useTranslations } from "next-intl";
import { Page } from "@/components/ui/page";
import { ApprovalList } from "@/features/approvals/approval-list";

export default function ApprovalsPage() {
  return (
    <Page heading={useTranslations("nav")("approvals")}>
      <ApprovalList />
    </Page>
  );
}
