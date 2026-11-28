/** Handoff receipts: setter -> translator -> approver. Owner: P1. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";
import { FEED_MS } from "./polling";

export type HandoffRow = Schemas["HandoffRow"];
export type HandoffsOut = Schemas["HandoffsOut"];
export type CanSend = Schemas["CanSend"];

export function useHandoffs() {
  return useQuery({
    queryKey: ["handoffs"],
    queryFn: () => apiFetch<HandoffsOut>("/handoffs"),
    refetchInterval: FEED_MS,
  });
}

function useInvalidate() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: ["handoffs"] });
    qc.invalidateQueries({ queryKey: ["papers"] });
  };
}

export function useSendHandoff() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: { block_id: string; to_code?: string | null }) =>
      apiFetch<HandoffRow>("/handoffs/send", { json: { to_code: null, ...body } }),
    onSuccess: invalidate,
  });
}

export function useReceiveHandoff() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<Schemas["ReceiveOut"]>(`/handoffs/${id}/receive`, { method: "POST" }),
    onSuccess: invalidate,
  });
}
