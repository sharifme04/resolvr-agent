import { api, resultOf, type Schemas } from "./client";

export type MessageSide = "customer" | "staff";

export interface NewMessage {
  /** Chosen here and kept for a retry, so a message is never stored twice. */
  readonly id: string;
  readonly body: string;
}

export const openShop = () => resultOf(api.POST("/v1/sandboxes"));

export const startConversation = (customerId: string) =>
  resultOf(api.POST("/v1/conversations", { body: { customer_id: customerId } }));

export function sendMessage(side: MessageSide, conversationId: string, body: NewMessage) {
  const params = { path: { conversation_id: conversationId } };
  return side === "customer"
    ? resultOf(api.POST("/v1/conversations/{conversation_id}/messages", { params, body }))
    : resultOf(
        api.POST("/v1/staff/conversations/{conversation_id}/messages", { params, body }),
      );
}

export function changeStatus(
  conversationId: string,
  status: Schemas["ConversationStatus"],
) {
  const params = { path: { conversation_id: conversationId } };
  return resultOf(
    api.POST("/v1/staff/conversations/{conversation_id}/status", {
      params,
      body: { status },
    }),
  );
}

export function decideApproval(approvalId: string, decision: Schemas["Decision"]) {
  const params = { path: { approval_id: approvalId } };
  return resultOf(
    api.POST("/v1/staff/approvals/{approval_id}/decision", {
      params,
      body: { decision, note: "" },
    }),
  );
}
