import { useTranslations } from "next-intl";
import { Page } from "@/components/ui/page";
import { Metrics } from "@/features/metrics/metrics";

export default function NumbersPage() {
  return (
    <Page heading={useTranslations("numbers")("heading")}>
      <Metrics />
    </Page>
  );
}
