/** PaperDNA hooks (PLAN.md 4.6). Owner: P2. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";

export type CompareOut = Schemas["CompareOut"];
export type Booklet = Schemas["Booklet"];

export function useCompare(a: string | null, b: string | null) {
  return useQuery({
    queryKey: ["dna", "compare", a, b],
    queryFn: () => apiFetch<CompareOut>("/copies/compare", { query: { a, b } }),
    enabled: !!a && !!b && a !== b,
  });
}

export function useBooklet(id: number | null) {
  return useQuery({
    queryKey: ["dna", "booklet", id],
    queryFn: () => apiFetch<Booklet>(`/booklets/${id}`),
    enabled: id != null,
  });
}

export function useGenerateBooklets() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (paperId: string) =>
      apiFetch<Schemas["BookletsOut"]>(`/booklets/generate/${paperId}`, { json: { seed: 42 } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["papers"] }),
  });
}

export type SignoffItem = Schemas["SignoffItem"];

export function useSignoffQueue(enabled = true) {
  return useQuery({
    queryKey: ["dna", "signoff"],
    queryFn: () => apiFetch<SignoffItem[]>("/signoff"),
    enabled,
  });
}

export function useSignoffCounts(enabled = true) {
  return useQuery({
    queryKey: ["dna", "signoff", "counts"],
    queryFn: () => apiFetch<Schemas["SignoffCounts"]>("/signoff/counts"),
    enabled,
  });
}

export function useSignoff() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      decision,
      note,
    }: {
      id: string;
      decision: "approve" | "revise";
      note?: string;
    }) =>
      apiFetch<Schemas["SignoffCounts"]>(`/signoff/${id}`, {
        json: { decision, note: note ?? null },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["dna", "signoff"] }),
  });
}

export function useRegenerateCodebook() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<Schemas["CodebookOut"]>("/codebook/generate", { json: {} }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["dna"] }),
  });
}
