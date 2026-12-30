import { CustomerChat } from "@/features/chat/customer-chat";

export default async function ChatPage({ params }: PageProps<"/chat/[id]">) {
  return <CustomerChat conversationId={(await params).id} />;
}
