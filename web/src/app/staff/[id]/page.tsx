import { StaffConversation } from "@/features/staff/staff-conversation";

export default async function StaffConversationPage({
  params,
}: PageProps<"/staff/[id]">) {
  return <StaffConversation conversationId={(await params).id} />;
}
