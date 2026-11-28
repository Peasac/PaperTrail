/** LeakRadar, Attribution and LeakWatch hooks (PLAN.md 4.7, 4.8). Owner: P3. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { API_BASE, apiFetch, type Schemas } from "./client";
import { FEED_MS } from "./polling";

export type Leak = Schemas["Leak"];
export type LeakSummary = Schemas["LeakSummary"];
export type Attribution = Schemas["Attribution"];
export type WatchStatus = Schemas["WatchStatusOut"];

export interface UploadOut {
  leak_id: string;
  sha256: string;
  duplicate_of: string | null;
  status: "processing";
}

export function useLeaks(includeRedteam = false) {
  return useQuery({
    queryKey: ["leaks", includeRedteam],
    queryFn: () =>
      apiFetch<LeakSummary[]>("/leaks", { query: { include_redteam: includeRedteam, limit: 100 } }),
    refetchInterval: FEED_MS,
  });
}

/** Polls every second while the leak is still processing. */
export function useLeak(id: string | null) {
  return useQuery({
    queryKey: ["leak", id],
    queryFn: () => apiFetch<Leak>(`/leaks/${id}`),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data?.status === "processing" ? 1000 : false),
  });
}

export function useAttribution(id: string | null, ready: boolean) {
  return useQuery({
    queryKey: ["attribution", id],
    queryFn: () => apiFetch<Attribution>(`/leaks/${id}/attribution`),
    enabled: !!id && ready,
  });
}

export function useUploadLeak() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { file?: File | Blob | null; text?: string }) => {
      const f = new FormData();
      if (input.file) f.set("file", input.file);
      if (input.text) f.set("text", input.text);
      return apiFetch<UploadOut>("/leaks", { form: f, method: "POST" });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["leaks"] });
      qc.invalidateQueries({ queryKey: ["watch"] });
    },
  });
}

export function useWatchFeed() {
  return useQuery({
    queryKey: ["watch", "feed"],
    queryFn: () => apiFetch<LeakSummary[]>("/watch/feed"),
    refetchInterval: FEED_MS,
  });
}

export function useWatchStatus() {
  return useQuery({
    queryKey: ["watch", "status"],
    queryFn: () => apiFetch<WatchStatus>("/watch/status"),
    refetchInterval: FEED_MS * 2,
  });
}

export function useRunWatch() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (sources?: string[]) =>
      apiFetch<Schemas["RunOut"]>("/watch/run", { json: { sources: sources ?? null } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["watch"] });
      qc.invalidateQueries({ queryKey: ["leaks"] });
      qc.invalidateQueries({ queryKey: ["summary"] });
      qc.invalidateQueries({ queryKey: ["seals", "alerts"] });
    },
  });
}

export function evidenceUrl(leakId: string) {
  return `${API_BASE}/evidence/${leakId}.pdf`;
}

export function useSubmitTip() {
  return useMutation({
    mutationFn: (input: { file: File; note?: string }) => {
      const f = new FormData();
      f.set("file", input.file);
      if (input.note) f.set("note", input.note);
      return apiFetch<Schemas["TipOut"]>("/tipline", { form: f, method: "POST" });
    },
  });
}
