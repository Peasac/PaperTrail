/** Red Team Lab hooks (PLAN.md 4.9). Owner: P3. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";

export type AttackInfo = Schemas["AttackInfoOut"];
export type AttackOut = Schemas["AttackOut"];
export type MonteCarloOut = Schemas["MonteCarloOut"];
export type RunRow = Schemas["RunRow"];

export function useAttacks() {
  return useQuery({
    queryKey: ["redteam", "attacks"],
    queryFn: () => apiFetch<AttackInfo[]>("/redteam/attacks"),
  });
}

export function useRuns() {
  return useQuery({
    queryKey: ["redteam", "runs"],
    queryFn: () => apiFetch<RunRow[]>("/redteam/runs"),
  });
}

export function useRunAttack() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["AttackIn"]) =>
      apiFetch<AttackOut>("/redteam/attack", { json: body }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["redteam", "runs"] });
      qc.invalidateQueries({ queryKey: ["ledger"] });
    },
  });
}

export function useMonteCarlo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["MonteCarloIn"]) =>
      apiFetch<MonteCarloOut>("/redteam/montecarlo", { json: body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["redteam", "runs"] }),
  });
}

export function useCalibrate() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["CalibrateIn"]) =>
      apiFetch<Schemas["CalibrateOut"]>("/redteam/calibrate", { json: body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["redteam"] }),
  });
}

export type ChannelResult = Schemas["ChannelResult"];
export type Rate = Schemas["RateResult"];
export type ResultsBody = Schemas["ResultsBody"];
export type ResultsOut = Schemas["ResultsOut"];

export function useResults() {
  return useQuery({
    queryKey: ["results"],
    queryFn: () => apiFetch<ResultsOut>("/results"),
    refetchInterval: (q) => (q.state.data?.running ? 3000 : false),
  });
}

export function useRunResults() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<Schemas["ResultsRunOut"]>("/results/run", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["results"] }),
  });
}

export type Engines = Schemas["EnginesOut"];

/** Which matching and OCR engines this build uses, in plain words. */
export function useEngines() {
  return useQuery({
    queryKey: ["engines"],
    queryFn: () => apiFetch<Engines>("/engines"),
    staleTime: 60_000,
  });
}
