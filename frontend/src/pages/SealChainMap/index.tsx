/**
 * SealChain HQ map (guide screen 6). Owner: P1. Template: atlas.
 * Live: GET /packets/status and GET /alerts poll every 1-2 s; scans show within seconds.
 */
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import L from "leaflet";
import { CircleMarker, MapContainer, Marker, Polyline, TileLayer, Tooltip } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { useAuth } from "@/auth/AuthProvider";
import { useClock, useHealth, useSetClock } from "@/api/platform";
import {
  useAckAlert,
  useAlerts,
  usePacket,
  usePackets,
  useTrips,
  type PacketStatus,
} from "@/api/seals";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { AlertFeed } from "@/components/Alerts";
import { Button } from "@/components/Button";
import { CodeText } from "@/components/Codes";
import { DataTable, type Column } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { StatusChip } from "@/components/StatusChip";
import { countBy, placePacket, sitesFrom, type Site } from "@/lib/custody";
import { formatIST } from "@/lib/format";
import { packetTone } from "@/lib/status";
import { cn } from "@/lib/cn";

const INK = "#290907";
const UMBER = "#57473A";
const MOSS = "#6E8658";
const STEEL = "#73A1B2";
const INK_RED = "#290907";
const TRIP_ALERT = new Set(["stopped", "off_route", "silent"]);

/** Text-first map markers: a shape plus a label, never colour alone (rule 8). */
function labelIcon(text: string, variant: "site" | "road" | "red" | "count") {
  const styles: Record<typeof variant, string> = {
    site: "background:#F7F4EF;color:#290907;border:1px solid rgba(41,9,7,.35)",
    road: "background:#73A1B2;color:#290907;border:1px solid #290907",
    red: "background:#290907;color:#EFE9E1;border:1px solid #290907",
    count: "background:#D0D5CE;color:#57473A;border:1px solid rgba(41,9,7,.25)",
  };
  const mark =
    variant === "site"
      ? '<span style="display:inline-block;width:8px;height:8px;background:#57473A;margin-right:5px"></span>'
      : variant === "red"
        ? '<span style="display:inline-block;width:8px;height:8px;background:#EFE9E1;margin-right:5px"></span>'
        : "";
  return L.divIcon({
    className: "",
    iconSize: undefined,
    html: `<div style="${styles[variant]};font:500 11px 'JetBrains Mono Variable',monospace;padding:2px 6px;border-radius:6px;white-space:nowrap;transform:translate(-50%,-50%);display:inline-flex;align-items:center">${mark}${text}</div>`,
  });
}

function siteKeyOf(p: PacketStatus): string | null {
  const last = [...p.route].reverse().find((r) => r.done);
  if (!last) return "press";
  if (last.name.includes("press")) return "press";
  if (last.name.includes("warehouse")) return "warehouse";
  return p.centre_id;
}

function ClockControls() {
  const health = useHealth();
  const clock = useClock();
  const setClock = useSetClock();
  const [last, setLast] = useState<string | null>(null);
  if (!health.data?.demo_mode) return null;
  const go = async (body: { action: "advance" | "reset"; minutes?: number }) => {
    const r = await setClock.mutateAsync(body);
    setLast(r.alerts_raised.length ? `${r.alerts_raised.length} new alerts` : "no new alerts");
  };
  return (
    <div className="flex flex-col gap-2">
      <TileLabel className="mb-1">Demo clock</TileLabel>
      <p className="text-sm text-umber">
        {clock.data?.offset_minutes
          ? `Running ${Math.round(clock.data.offset_minutes)} min ahead.`
          : "Real time."}{" "}
        Moving time runs the alert engine at once.
      </p>
      <div className="grid grid-cols-3 gap-2">
        {[15, 30, 60].map((m) => (
          <Button
            key={m}
            size="sm"
            variant="secondary"
            loading={setClock.isPending}
            onClick={() => go({ action: "advance", minutes: m })}
          >
            +{m} min
          </Button>
        ))}
      </div>
      <Button size="sm" variant="ghost" onClick={() => go({ action: "reset" })}>
        Back to real time
      </Button>
      {last && <p className="text-xs text-umber">Last change: {last}.</p>}
      {setClock.error ? <ErrorState error={setClock.error} /> : null}
    </div>
  );
}

function PacketPanel({ id }: { id: string | null }) {
  const detail = usePacket(id);
  if (!id)
    return (
      <EmptyState title="Select a packet">Pick one on the map or in the table below.</EmptyState>
    );
  if (detail.error) return <ErrorState error={detail.error} />;
  const d = detail.data;
  if (!d) return <LoadingTile className="h-40" />;
  const now = Date.now();
  return (
    <div className="flex flex-col gap-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="display text-lg">{d.packet_id}</span>
        <StatusChip tone={packetTone[d.status] ?? "neutral"} label={d.status_label} />
      </div>
      <p className="text-umber">
        {d.type === "envelope" ? `Envelope in ${d.parent_id}` : "Container"} for {d.centre_name}
      </p>
      <ol className="flex flex-col gap-1.5">
        {d.route.map((r) => {
          const overdue = !r.done && new Date(r.window_end).getTime() < now;
          return (
            <li key={r.seq} className="grid grid-cols-[auto,1fr,auto] items-baseline gap-2">
              <span className={cn("font-mono text-xs", r.done ? "text-ink" : "text-umber")}>
                {r.seq}
              </span>
              <span className={cn(r.done ? "text-ink" : "text-umber")}>
                {r.name}
                {r.kind === "open" && (
                  <span className="text-xs text-umber"> · {r.required_scanners} officials</span>
                )}
              </span>
              <span className="font-mono text-xs">
                {r.done ? "done" : overdue ? "overdue" : `by ${formatIST(r.window_end)}`}
              </span>
            </li>
          );
        })}
      </ol>
      {d.scans.length > 0 && (
        <div>
          <div className="mb-1 text-micro uppercase tracking-[0.12em] text-umber">
            Scans, by when they happened
          </div>
          <ul className="flex flex-col gap-1">
            {d.scans.slice(0, 6).map((s) => {
              const delayed =
                Math.abs(new Date(s.server_time).getTime() - new Date(s.scanned_at).getTime()) >
                60_000;
              return (
                <li key={s.id} className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
                  <span className="font-mono">{formatIST(s.scanned_at)}</span>
                  <span>{s.checkpoint_name ?? "no checkpoint"}</span>
                  <span className="font-mono text-umber">{s.user_code}</span>
                  {delayed && (
                    <span className="text-umber">
                      received at <span className="font-mono">{formatIST(s.server_time)}</span>
                    </span>
                  )}
                  {s.late_sync && <StatusChip tone="info" label="Synced from offline" />}
                  {!s.device_time_trusted && (
                    <StatusChip tone="amber" label="Device time not trusted" />
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {d.handlers.length > 0 && (
        <div>
          <div className="mb-1 text-micro uppercase tracking-[0.12em] text-umber">Handled by</div>
          <div className="flex flex-wrap gap-1.5">
            {d.handlers.map((h) => (
              <CodeText key={h.user_code}>{h.user_code}</CodeText>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function SealChainMapPage() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const selected = params.get("packet");
  const select = (id: string) => setParams({ packet: id }, { replace: true });
  const packets = usePackets();
  const alerts = useAlerts({});
  const ack = useAckAlert();
  const canAck = user?.role === "official" || user?.role === "admin";
  const selectedDetail = usePacket(selected);
  const trips = useTrips();
  const liveTrips = (trips.data ?? []).filter((t) => t.status === "active" && t.last);
  const tracked = new Set(liveTrips.map((t) => t.packet_id));
  const selectedTrails = (trips.data ?? []).filter(
    (t) => t.status === "ended" && t.packet_id === selected && t.trail.length > 1,
  );

  const list = useMemo(() => packets.data?.packets ?? [], [packets.data]);
  const now = useMemo(
    () => (packets.data ? new Date(packets.data.now) : new Date()),
    [packets.data],
  );
  const sites = useMemo(() => sitesFrom(list), [list]);
  const placed = useMemo(() => list.map((p) => placePacket(p, now)), [list, now]);
  const counts = countBy(list);
  const bySite = useMemo(() => {
    const m: Record<string, { total: number; red: number }> = {};
    for (const p of list) {
      const pl = placed.find((x) => x.packet.packet_id === p.packet_id);
      if (pl?.estimated) continue;
      const key = siteKeyOf(p);
      if (!key) continue;
      m[key] ??= { total: 0, red: 0 };
      m[key]!.total += 1;
      if (p.status === "alert") m[key]!.red += 1;
    }
    return m;
  }, [list, placed]);
  const siteOf = (key: string): Site | undefined => sites.find((s) => s.key === key);
  const press = siteOf("press");
  const wh = siteOf("warehouse");
  const bounds = sites.length
    ? (L.latLngBounds(sites.map((s) => [s.lat, s.lng])).pad(0.25) as L.LatLngBounds)
    : undefined;

  const columns: Column<PacketStatus>[] = [
    { key: "id", header: "Packet", render: (p) => <CodeText>{p.packet_id}</CodeText> },
    {
      key: "type",
      header: "Type",
      render: (p) => (p.type === "container" ? "Container" : `Envelope · ${p.parent_id}`),
    },
    {
      key: "centre",
      header: "Centre",
      render: (p) => <span className="font-mono">{p.centre_id}</span>,
    },
    {
      key: "status",
      header: "Status",
      render: (p) => <StatusChip tone={packetTone[p.status] ?? "neutral"} label={p.status_label} />,
    },
    {
      key: "last",
      header: "Last scan",
      render: (p) =>
        p.last_scan ? (
          <span className="text-xs">
            <span className="font-mono">{formatIST(p.last_scan.at)}</span> ·{" "}
            {p.last_scan.checkpoint_name} ·{" "}
            <span className="font-mono">{p.last_scan.user_code}</span>
          </span>
        ) : (
          <span className="text-umber">none</span>
        ),
    },
    {
      key: "next",
      header: "Next",
      hideOnPhone: true,
      render: (p) =>
        p.next_checkpoint ? (
          <span className="text-xs">
            {p.next_checkpoint.name} by{" "}
            <span className="font-mono">{formatIST(p.next_checkpoint.window_end)}</span>
          </span>
        ) : (
          <span className="text-xs text-umber">route complete</span>
        ),
    },
  ];

  return (
    <>
      <BentoGrid template="atlas">
        <Tile area="title" label="Custody map">
          <TileLabel>SealChain</TileLabel>
          <h1 className="display text-[1.5rem] md:text-display-md">Custody map</h1>
          <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
            {(
              [
                ["Urgent alert", counts.alert ?? 0],
                ["In transit", counts.in_transit ?? 0],
                ["At centre", counts.at_centre ?? 0],
                ["Opened", counts.opened ?? 0],
              ] as const
            ).map(([k, v]) => (
              <div key={k}>
                <dt className="text-xs text-umber">{k}</dt>
                <dd className="text-xl font-medium tabular-nums">{v}</dd>
              </div>
            ))}
          </dl>
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Map">
          {packets.error ? (
            <ErrorState error={packets.error} className="m-4" />
          ) : !packets.data ? (
            <LoadingTile className="absolute inset-0" />
          ) : (
            <MapContainer
              bounds={bounds}
              className="map-muted absolute inset-0 z-0"
              scrollWheelZoom={false}
              attributionControl
            >
              <TileLayer
                url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              />
              {press && wh && (
                <Polyline
                  positions={[
                    [press.lat, press.lng],
                    [wh.lat, wh.lng],
                  ]}
                  pathOptions={{ color: UMBER, weight: 2, dashArray: "6 6" }}
                />
              )}
              {wh &&
                sites
                  .filter((s) => s.kind === "centre")
                  .map((c) => (
                    <Polyline
                      key={c.key}
                      positions={[
                        [wh.lat, wh.lng],
                        [c.lat, c.lng],
                      ]}
                      pathOptions={{ color: UMBER, weight: 2, dashArray: "6 6" }}
                    />
                  ))}
              {selectedDetail.data && (
                <Polyline
                  positions={selectedDetail.data.route
                    .filter((r) => r.done)
                    .map((r) => [r.lat, r.lng] as [number, number])}
                  pathOptions={{ color: MOSS, weight: 5 }}
                />
              )}
              {sites.map((s) => (
                <Marker
                  key={s.key}
                  position={[s.lat, s.lng]}
                  icon={labelIcon(s.label.toUpperCase(), "site")}
                />
              ))}
              {sites.map((s) => {
                const c = bySite[s.key];
                if (!c) return null;
                const text = c.red ? `${c.total} here · ${c.red} urgent` : `${c.total} here`;
                return (
                  <Marker
                    key={`count-${s.key}`}
                    position={[s.lat - 0.006, s.lng]}
                    icon={labelIcon(text, c.red ? "red" : "count")}
                  />
                );
              })}
              {selectedTrails.map((t) => (
                <Polyline
                  key={t.id}
                  positions={t.trail as [number, number][]}
                  pathOptions={{ color: MOSS, weight: 3, opacity: 0.9 }}
                />
              ))}
              {liveTrips.map((t) => (
                <Polyline
                  key={`trail-${t.id}`}
                  positions={t.trail as [number, number][]}
                  pathOptions={{
                    color: TRIP_ALERT.has(t.state) ? INK_RED : STEEL,
                    weight: 4,
                    dashArray: t.state === "silent" ? "4 6" : undefined,
                  }}
                />
              ))}
              {liveTrips.map((t) => (
                <Marker
                  key={`van-${t.id}`}
                  position={[t.last!.lat, t.last!.lng]}
                  icon={labelIcon(
                    `${t.driver_code} · ${t.packet_id} · ${t.state_label.toLowerCase()}`,
                    TRIP_ALERT.has(t.state) ? "red" : "road",
                  )}
                  eventHandlers={{ click: () => select(t.packet_id) }}
                />
              ))}
              {placed
                .filter(
                  (p) =>
                    p.estimated &&
                    p.packet.type === "container" &&
                    !tracked.has(p.packet.packet_id),
                )
                .map((p) => (
                  <Marker
                    key={p.packet.packet_id}
                    position={[p.lat, p.lng]}
                    icon={labelIcon(`${p.packet.packet_id} · est.`, "road")}
                    eventHandlers={{ click: () => select(p.packet.packet_id) }}
                  />
                ))}
              {selectedDetail.data?.route.map((r) => (
                <CircleMarker
                  key={r.seq}
                  center={[r.lat, r.lng]}
                  radius={r.done ? 7 : 5}
                  pathOptions={{
                    color: INK,
                    weight: 2,
                    fillColor: r.done ? MOSS : "#F7F4EF",
                    fillOpacity: 1,
                  }}
                >
                  <Tooltip>{`${r.seq}. ${r.name}${r.done ? " (done)" : ""}`}</Tooltip>
                </CircleMarker>
              ))}
            </MapContainer>
          )}
          <div className="pointer-events-none absolute bottom-3 left-3 z-[500] rounded-full bg-paper-50/90 px-2.5 py-0.5 text-xs text-umber">
            &ldquo;est.&rdquo; = position estimated between two scans · line = driver&apos;s
            reported trail
          </div>
        </Tile>

        <Tile area="card" label="Alerts">
          <TileLabel>Alerts</TileLabel>
          {alerts.error ? (
            <ErrorState error={alerts.error} />
          ) : !alerts.data ? (
            <LoadingTile className="h-32" />
          ) : (
            <div className="max-h-[420px] overflow-y-auto pr-1">
              <AlertFeed
                alerts={alerts.data}
                compact
                renderAction={
                  canAck
                    ? (a) => (
                        <Button
                          size="sm"
                          variant="ghost"
                          loading={ack.isPending}
                          onClick={() => ack.mutate({ id: a.id })}
                        >
                          Acknowledge
                        </Button>
                      )
                    : undefined
                }
              />
            </div>
          )}
        </Tile>

        <Tile area="text" label="Selected packet">
          <TileLabel>Selected packet</TileLabel>
          <PacketPanel id={selected} />
        </Tile>

        <Tile area="cta" label="Clock">
          {user?.role === "admin" ? (
            <ClockControls />
          ) : (
            <p className="text-sm text-umber">
              Scans from the phone scanner appear here within two seconds.
            </p>
          )}
        </Tile>
      </BentoGrid>

      <WorkArea title="All packets">
        {!packets.data ? (
          <LoadingTile className="h-48" />
        ) : (
          <DataTable
            caption="All packets"
            columns={columns}
            rows={list}
            rowKey={(p) => p.packet_id}
            onRowClick={(p) => select(p.packet_id)}
            rowClassName={(p) => (p.packet_id === selected ? "bg-mist" : undefined)}
          />
        )}
      </WorkArea>
    </>
  );
}
