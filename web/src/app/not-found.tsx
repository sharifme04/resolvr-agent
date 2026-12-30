import Link from "next/link";
import { useTranslations } from "next-intl";
import { MessagePage } from "@/components/ui/message-page";

export default function NotFoundPage() {
  const text = useTranslations("error");
  return (
    <MessagePage heading={text("notFound")}>
      <Link href="/">{text("home")}</Link>
    </MessagePage>
  );
}
