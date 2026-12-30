import { queryOptions } from "@tanstack/react-query";
import { api, resultOf } from "./client";

/** Staff screens have no live stream; asking again this often feels live enough. */
const STAFF_REFRESH_MS = 4_000;

export const customersQuery = queryOptions({
  queryKey: ["customers"],
  queryFn: () => resultOf(api.GET("/v1/customers")),
});

export function conversationQuery(conversationId: string) {
  const params = { path: { conversation_id: conversationId } };
  return queryOptions({
    queryKey: ["conversation", conversationId],
    queryFn: () => resultOf(api.GET("/v1/conversations/{conversation_id}", { params })),
  });
}

export function runsQuery(conversationId: string) {
  const params = { path: { conversation_id: conversationId } };
  return queryOptions({
    queryKey: ["runs", conversationId],
    queryFn: () =>
      resultOf(api.GET("/v1/staff/conversations/{conversation_id}/runs", { params })),
    refetchInterval: STAFF_REFRESH_MS,
  });
}

export const inboxQuery = queryOptions({
  queryKey: ["inbox"],
  queryFn: () => resultOf(api.GET("/v1/staff/conversations")),
  refetchInterval: STAFF_REFRESH_MS,
});

export const approvalsQuery = queryOptions({
  queryKey: ["approvals"],
  queryFn: () => resultOf(api.GET("/v1/staff/approvals")),
  refetchInterval: STAFF_REFRESH_MS,
});

export const metricsQuery = queryOptions({
  queryKey: ["metrics"],
  queryFn: () => resultOf(api.GET("/v1/staff/metrics")),
  refetchInterval: STAFF_REFRESH_MS,
});
