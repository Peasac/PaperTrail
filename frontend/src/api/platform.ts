/** Platform hooks (PLAN.md 4.1). Owner: P1. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";
import { FEED_MS, liveInterval } from "./polling";

export type Health = Schemas["Health"];
export type Summary = Schemas["SummaryOut"];
export type Clock = Schemas["ClockOut"];
export type Alert = Schemas["Alert"];
export type Role = Schemas["LoginIn"]["role"];

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: () => apiFetch<Health>("/health"),
    staleTime: 30_000,
    refetchInterval: 30_000,
  });
}

export function useLogin() {
  return useMutation({
    mutationFn: (body: Schemas["LoginIn"]) =>
      apiFetch<Schemas["LoginOut"]>("/auth/login", { json: body }),
  });
}

export function useUsers(role?: string) {
  return useQuery({
    queryKey: ["users", role ?? "all"],
    queryFn: () => apiFetch<Schemas["User"][]>("/users", { query: { role } }),
  });
}

export function useClock() {
  return useQuery({
    queryKey: ["clock"],
    queryFn: () => apiFetch<Clock>("/demo/clock"),
    refetchInterval: 15_000,
  });
}

export function useSetClock() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["ClockIn"]) =>
      apiFetch<Schemas["ClockChangeOut"]>("/demo/clock", { json: body }),
    // time moved: every time-dependent view must refresh at once
    onSuccess: () => qc.invalidateQueries(),
  });
}

export function useSummary(enabled = true) {
  return useQuery({
    queryKey: ["summary"],
    queryFn: () => apiFetch<Summary>("/summary"),
    refetchInterval: FEED_MS,
    enabled,
  });
}

/** Interval for live views (HQ map, alert feed). */
export function useLiveInterval(): number {
  return liveInterval(useHealth().data?.demo_mode);
}
