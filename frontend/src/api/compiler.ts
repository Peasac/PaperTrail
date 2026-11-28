/** Risk Compiler and Phoenix hooks (PLAN.md 4.5). Owner: P2. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";

export type Paper = Schemas["Paper"];
export type PaperDetail = Schemas["PaperDetail"];
export type CompileIn = Schemas["CompileIn"];
export type CompileOut = Schemas["CompileOut"];
export type RebuildOut = Schemas["RebuildOut"];
export type QuarantineRow = Schemas["QuarantineRow"];
export type AdvisorInputs = Schemas["AdvisorInputs"];

export function usePapers() {
  return useQuery({ queryKey: ["papers"], queryFn: () => apiFetch<Paper[]>("/papers") });
}

export function usePaper(id: string | null | undefined) {
  return useQuery({
    queryKey: ["papers", id],
    queryFn: () => apiFetch<PaperDetail>(`/papers/${id}`),
    enabled: !!id,
  });
}

export function useCompile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<CompileIn>) =>
      apiFetch<CompileOut>("/papers/compile", { json: body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["papers"] }),
  });
}

export function useApprove() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      decision,
      note,
    }: {
      id: string;
      decision: "approve" | "reject";
      note?: string;
    }) =>
      apiFetch<Schemas["ApproveOut"]>(`/papers/${id}/approve`, {
        json: { decision, note: note ?? null },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["papers"] });
      qc.invalidateQueries({ queryKey: ["summary"] });
      qc.invalidateQueries({ queryKey: ["phoenix"] });
    },
  });
}

export function useQuarantine() {
  return useQuery({
    queryKey: ["phoenix", "quarantine"],
    queryFn: () => apiFetch<QuarantineRow[]>("/phoenix/quarantine"),
  });
}

export function useQuarantineItems() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["QuarantineIn"]) =>
      apiFetch<Schemas["QuarantineOut"]>("/phoenix/quarantine", { json: body }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["phoenix"] });
      qc.invalidateQueries({ queryKey: ["papers"] });
    },
  });
}

export function useRebuild() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ paperId, inputs }: { paperId: string; inputs?: AdvisorInputs }) =>
      apiFetch<RebuildOut>(`/phoenix/rebuild/${paperId}`, {
        json: { advisor_inputs: inputs ?? null },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["papers"] }),
  });
}
