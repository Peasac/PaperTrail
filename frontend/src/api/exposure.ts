/** ExposureGuard hooks (PLAN.md 4.4). Owner: P2. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";
import { FEED_MS } from "./polling";

export type Assignment = Schemas["Assignment"];
export type AssignmentIn = Schemas["AssignmentIn"];
export type BlockInfo = Schemas["BlockInfo"];
export type GraphOut = Schemas["GraphOut"];
export type BehaviourScore = Schemas["BehaviourScore"];
export type Workspace = Schemas["Workspace"];
export type RoughSheet = Schemas["RoughSheet"];

export function useAssignments(userCode?: string) {
  return useQuery({
    queryKey: ["exposure", "assignments", userCode ?? null],
    queryFn: () => apiFetch<Assignment[]>("/assignments", { query: { user_code: userCode } }),
  });
}

export function useBlocks() {
  return useQuery({
    queryKey: ["exposure", "blocks"],
    queryFn: () => apiFetch<BlockInfo[]>("/blocks"),
  });
}

export function useProjection(userCode: string | null, blockId: string | null) {
  return useQuery({
    queryKey: ["exposure", "projection", userCode, blockId],
    queryFn: () =>
      apiFetch<Schemas["ProjectionOut"]>("/assignments/projection", {
        query: { user_code: userCode, block_id: blockId },
      }),
    enabled: !!userCode,
  });
}

export function useCreateAssignment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: AssignmentIn) =>
      apiFetch<Schemas["AssignmentOut"]>("/assignments", { json: body }),
    // a refused assignment is recorded too, so refresh either way
    onSettled: () => qc.invalidateQueries({ queryKey: ["exposure"] }),
  });
}

export function useGraph(userCode?: string | null) {
  return useQuery({
    queryKey: ["exposure", "graph", userCode ?? null],
    queryFn: () => apiFetch<GraphOut>("/exposure/graph", { query: { user_code: userCode } }),
  });
}

export function useMatrix(paperId?: string | null) {
  return useQuery({
    queryKey: ["exposure", "matrix", paperId ?? null],
    queryFn: () =>
      apiFetch<Schemas["MatrixOut"]>("/exposure/matrix", { query: { paper_id: paperId } }),
  });
}

export function useBehaviour() {
  return useQuery({
    queryKey: ["exposure", "behaviour"],
    queryFn: () => apiFetch<BehaviourScore[]>("/behaviour/scores"),
  });
}

export function useRoughSheets(userCode?: string, enabled = true) {
  return useQuery({
    queryKey: ["exposure", "rough", userCode ?? null],
    queryFn: () => apiFetch<RoughSheet[]>("/rough-sheets", { query: { user_code: userCode } }),
    refetchInterval: FEED_MS,
    enabled,
  });
}

export function useStartSession() {
  return useMutation({
    mutationFn: (body: { device_label: string; room_id?: string | null }) =>
      apiFetch<Schemas["SessionOut"]>("/sessions/start", { json: body }),
  });
}

export function useWorkspace(sessionId: string | null) {
  return useQuery({
    queryKey: ["exposure", "workspace", sessionId],
    queryFn: () => apiFetch<Workspace>("/workspace", { query: { session_id: sessionId } }),
    enabled: !!sessionId,
    refetchInterval: FEED_MS * 6,
  });
}

export function useRecordAccess() {
  return useMutation({
    mutationFn: (body: Schemas["AccessIn"]) =>
      apiFetch<Schemas["AccessOut"]>("/access", { json: body }),
  });
}

export function useIssueRough() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { user_code: string; count: number }) =>
      apiFetch<Schemas["RoughIssueOut"]>("/rough-sheets/issue", { json: body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["exposure"] }),
  });
}

export interface RoughReturnOut {
  returned: number;
  missing: string[];
  alert?: Schemas["Alert"];
}

export function useReturnRough() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { user_code: string; serials: string[] }) =>
      apiFetch<RoughReturnOut>("/rough-sheets/return", { json: body }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["exposure"] });
      qc.invalidateQueries({ queryKey: ["seals", "alerts"] });
      qc.invalidateQueries({ queryKey: ["summary"] });
    },
  });
}
