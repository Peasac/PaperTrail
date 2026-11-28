/** PaperDNA hooks (PLAN.md 4.6). Owner: P2. */
import { useQuery } from "@tanstack/react-query";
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
