/** Name reveals: two officials must approve before anyone sees who is behind a code. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";
import { FEED_MS } from "./polling";

export type Reveal = Schemas["Reveal"];
export type Identity = Schemas["IdentityOut"];

export function useReveals(enabled = true) {
  return useQuery({
    queryKey: ["reveals"],
    queryFn: () => apiFetch<Reveal[]>("/reveals"),
    refetchInterval: FEED_MS,
    enabled,
  });
}

export function useRequestReveal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["RevealIn"]) => apiFetch<Reveal>("/reveals", { json: body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reveals"] }),
  });
}

export function useDecideReveal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "approve" | "reject" }) =>
      apiFetch<Reveal>(`/reveals/${id}/decide`, { json: { decision, note: null } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reveals"] }),
  });
}

/** Fetched only when the user asks; every view is written to the ledger. */
export function useShowIdentity() {
  return useMutation({ mutationFn: (id: string) => apiFetch<Identity>(`/reveals/${id}/identity`) });
}
