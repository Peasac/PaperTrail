/** SealChain hooks (PLAN.md 4.3). Owner: P1. Map and alert feed poll at the live interval. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Schemas } from "./client";
import { useLiveInterval } from "./platform";

export type PacketStatus = Schemas["PacketStatus"];
export type PacketDetail = Schemas["PacketDetail"];
export type ScanRow = Schemas["ScanRow"];
export type ScanOut = Schemas["ScanOut"];
export type Alert = Schemas["Alert"];

export function usePackets(enabled = true) {
  const interval = useLiveInterval();
  return useQuery({
    queryKey: ["seals", "packets"],
    queryFn: () => apiFetch<Schemas["StatusOut"]>("/packets/status"),
    refetchInterval: interval,
    enabled,
  });
}

export function usePacket(id: string | null) {
  const interval = useLiveInterval();
  return useQuery({
    queryKey: ["seals", "packet", id],
    queryFn: () => apiFetch<PacketDetail>(`/packets/${encodeURIComponent(id!)}`),
    enabled: !!id,
    refetchInterval: interval,
  });
}

export function useAlerts(
  params: { open_only?: boolean; packet_id?: string } = {},
  enabled = true,
) {
  const interval = useLiveInterval();
  return useQuery({
    queryKey: ["seals", "alerts", params],
    queryFn: () => apiFetch<Alert[]>("/alerts", { query: params }),
    refetchInterval: interval,
    enabled,
  });
}

export function useRecentScans(limit = 30) {
  const interval = useLiveInterval();
  return useQuery({
    queryKey: ["seals", "scans", limit],
    queryFn: () => apiFetch<ScanRow[]>("/scans", { query: { limit } }),
    refetchInterval: interval * 2,
  });
}

export function useAckAlert() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, note }: { id: string; note?: string }) =>
      apiFetch<Alert>(`/alerts/${id}/ack`, { json: { note: note ?? null } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["seals"] });
      qc.invalidateQueries({ queryKey: ["summary"] });
    },
  });
}

export interface ScanInput {
  qr_payload: string;
  lat: number;
  lng: number;
  accuracy_m: number;
  device_time: string;
  device_id: string;
  queued_offline?: boolean;
  photo?: Blob | null;
}

export function scanForm(s: ScanInput): FormData {
  const f = new FormData();
  f.set("qr_payload", s.qr_payload);
  f.set("lat", String(s.lat));
  f.set("lng", String(s.lng));
  f.set("accuracy_m", String(Math.round(s.accuracy_m * 10) / 10));
  f.set("device_time", s.device_time);
  f.set("device_id", s.device_id);
  f.set("queued_offline", s.queued_offline ? "true" : "false");
  if (s.photo) f.set("photo", s.photo, "seal.jpg");
  return f;
}

export function useSubmitScan() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (s: ScanInput) => apiFetch<ScanOut>("/scans", { form: scanForm(s) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["seals"] });
      qc.invalidateQueries({ queryKey: ["summary"] });
    },
  });
}

export type Trip = Schemas["TripOut"];

/** Driver trips with trails, for the HQ map (live interval). */
export function useTrips(enabled = true) {
  const interval = useLiveInterval();
  return useQuery({
    queryKey: ["seals", "trips"],
    queryFn: () => apiFetch<Trip[]>("/trips"),
    refetchInterval: interval,
    enabled,
  });
}

export type FixIn = Schemas["FixIn"];

/** Driver phone: send buffered location fixes for the packets in the van. */
export function useSendPings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { fixes: FixIn[]; packet_ids: string[] | null }) =>
      apiFetch<Schemas["PingsOut"]>("/trips/pings", { json: body }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["seals"] });
      qc.invalidateQueries({ queryKey: ["alerts"] });
    },
  });
}
