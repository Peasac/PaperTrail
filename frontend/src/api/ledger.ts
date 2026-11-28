/** Witness Ledger hooks (PLAN.md 4.2). Owner: P1. */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";
import { FEED_MS } from "./polling";

export type LedgerEvent = Schemas["LedgerEvent"];
export type LedgerPage = Schemas["LedgerPage"];
export type VerifyResult = Schemas["VerifyResult"];
export type Checkpoint = Schemas["Checkpoint"];

export interface LedgerQuery {
  from_seq?: number;
  to_seq?: number;
  type?: string;
  object_id?: string;
  limit?: number;
  order?: "asc" | "desc";
}

export function useLedger(q: LedgerQuery, enabled = true) {
  return useQuery({
    queryKey: ["ledger", "events", q],
    queryFn: () => apiFetch<LedgerPage>("/ledger", { query: { ...q } }),
    refetchInterval: FEED_MS,
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useVerify(enabled = true) {
  return useQuery({
    queryKey: ["ledger", "verify"],
    queryFn: () => apiFetch<VerifyResult>("/ledger/verify"),
    enabled,
    staleTime: 0,
  });
}

export function useCheckpoints(enabled = true) {
  return useQuery({
    queryKey: ["ledger", "checkpoints"],
    queryFn: () => apiFetch<Checkpoint[]>("/ledger/checkpoints"),
    enabled,
  });
}

export function useCreateCheckpoint() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<Checkpoint>("/ledger/checkpoint", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ledger"] }),
  });
}

export function useTamper() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["TamperIn"]) =>
      apiFetch<Schemas["TamperOut"]>("/demo/tamper", { json: body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ledger"] }),
  });
}

export type LegalHold = Schemas["LegalHold"];

export function useHolds(enabled = true) {
  return useQuery({
    queryKey: ["ledger", "holds"],
    queryFn: () => apiFetch<LegalHold[]>("/ledger/holds"),
    refetchInterval: FEED_MS,
    enabled,
  });
}
