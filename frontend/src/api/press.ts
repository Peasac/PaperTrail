/** Press packing station: booklets scanned into their envelope, then sealed. Owner: P1. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";

export type EnvelopeRow = Schemas["EnvelopeRow"];
export type StationOut = Schemas["StationOut"];
export type PackOut = Schemas["PackOut"];
export type PackScanRow = Schemas["PackScanRow"];
export type DemoKind = Schemas["PackDemoIn"]["kind"];

export function usePressEnvelopes() {
  return useQuery({
    queryKey: ["press", "envelopes"],
    queryFn: () => apiFetch<EnvelopeRow[]>("/press/envelopes"),
  });
}

export function useStation(envelopeId: string | null) {
  return useQuery({
    queryKey: ["press", "station", envelopeId],
    queryFn: () => apiFetch<StationOut>(`/press/envelopes/${envelopeId}`),
    enabled: !!envelopeId,
  });
}

function useInvalidate() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: ["press"] });
    qc.invalidateQueries({ queryKey: ["packets"] });
  };
}

export function usePack(envelopeId: string | null) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (arg: { qr: string } | { demo: DemoKind }) =>
      "qr" in arg
        ? apiFetch<PackOut>(`/press/envelopes/${envelopeId}/pack`, {
            json: { qr_payload: arg.qr },
          })
        : apiFetch<PackOut>(`/press/envelopes/${envelopeId}/demo-scan`, {
            json: { kind: arg.demo },
          }),
    onSuccess: invalidate,
  });
}

export function useSeal(envelopeId: string | null) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: () =>
      apiFetch<StationOut>(`/press/envelopes/${envelopeId}/seal`, { method: "POST" }),
    onSuccess: invalidate,
  });
}

export function usePrintReserve() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: () => apiFetch<StationOut>("/press/reserve", { method: "POST" }),
    onSuccess: invalidate,
  });
}
