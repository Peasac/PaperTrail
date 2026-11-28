/**
 * Where each packet is, for the 2D map and the 3D custody view.
 * Scanned positions are real. Between two scans a packet's position is
 * interpolated along its route and flagged `estimated`, so the UI can say so.
 */
import type { PacketStatus } from "@/api/seals";

export interface Site {
  key: string; // "press" | "warehouse" | centre code
  label: string;
  kind: "press" | "warehouse" | "centre";
  lat: number;
  lng: number;
}

/** Sites come from the route plans themselves (no separate sites endpoint). */
export function sitesFrom(packets: PacketStatus[]): Site[] {
  const out = new Map<string, Site>();
  for (const p of packets) {
    for (const r of p.route) {
      const kind = r.name.includes("press")
        ? "press"
        : r.name.includes("warehouse")
          ? "warehouse"
          : "centre";
      const key = kind === "centre" ? p.centre_id : kind;
      if (!out.has(key)) {
        out.set(key, {
          key,
          kind,
          label: kind === "press" ? "Press" : kind === "warehouse" ? "Warehouse" : p.centre_id,
          lat: r.lat,
          lng: r.lng,
        });
      }
    }
  }
  return [...out.values()];
}

export interface Placed {
  packet: PacketStatus;
  lat: number;
  lng: number;
  estimated: boolean;
  /** 0..1 along the current leg when estimated */
  progress?: number;
  fromKey?: string;
  toKey?: string;
}

function siteKeyFor(p: PacketStatus, stopName: string): string {
  if (stopName.includes("press")) return "press";
  if (stopName.includes("warehouse")) return "warehouse";
  return p.centre_id;
}

export function placePacket(p: PacketStatus, now: Date): Placed {
  const route = p.route;
  const done = route.filter((r) => r.done);
  const last = done[done.length - 1];
  const next = route.find((r) => !r.done);
  const base = p.last_scan ?? (last ? { lat: last.lat, lng: last.lng, at: null } : null);

  if (!last) {
    const first = route[0];
    return { packet: p, lat: first?.lat ?? 0, lng: first?.lng ?? 0, estimated: false };
  }
  // moving between two places: last done stop and next stop are at different sites
  if (p.status === "in_transit" && next && (next.lat !== last.lat || next.lng !== last.lng)) {
    const leftAt = p.last_scan
      ? new Date(p.last_scan.at).getTime()
      : new Date(last.window_end).getTime();
    const due = new Date(next.window_end).getTime();
    const t = Math.min(0.92, Math.max(0.04, (now.getTime() - leftAt) / Math.max(1, due - leftAt)));
    return {
      packet: p,
      lat: last.lat + (next.lat - last.lat) * t,
      lng: last.lng + (next.lng - last.lng) * t,
      estimated: true,
      progress: t,
      fromKey: siteKeyFor(p, last.name),
      toKey: siteKeyFor(p, next.name),
    };
  }
  return { packet: p, lat: base?.lat ?? last.lat, lng: base?.lng ?? last.lng, estimated: false };
}

export const STATUS_ORDER = ["alert", "in_transit", "at_press", "at_centre", "opened"] as const;

export function countBy(packets: PacketStatus[]): Record<string, number> {
  const c: Record<string, number> = {};
  for (const p of packets) c[p.status] = (c[p.status] ?? 0) + 1;
  return c;
}

/** Input for the 3D custody scene. Envelopes riding inside a container are not drawn separately. */
export function toCustody(packets: PacketStatus[], now: Date) {
  const sites = sitesFrom(packets);
  const items = [];
  for (const p of packets) {
    const placed = placePacket(p, now);
    if (p.type === "envelope" && placed.estimated) continue; // inside its container
    const lastDone = [...p.route].reverse().find((r) => r.done);
    const siteKey = placed.estimated ? null : lastDone ? siteKeyFor(p, lastDone.name) : "press";
    items.push({
      id: p.packet_id,
      type: p.type,
      status: p.status,
      lat: placed.lat,
      lng: placed.lng,
      estimated: placed.estimated,
      siteKey,
      fromKey: placed.fromKey,
      toKey: placed.toKey,
      progress: placed.progress,
    });
  }
  return { sites, items };
}
