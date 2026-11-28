/**
 * Command Centre (HQ). Owner: P1. Template: hub.
 * Data: GET /summary (5 s), GET /packets/status (live), GET /ledger.
 */
import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/auth/AuthProvider";
import { useSummary } from "@/api/platform";
import { useLedger } from "@/api/ledger";
import { usePackets } from "@/api/seals";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { RevealList } from "@/components/Reveals";
import { AlertFeed } from "@/components/Alerts";
import { ButtonLink } from "@/components/Button";
import { CodeText } from "@/components/Codes";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { CustodyFallback } from "@/components/SceneFallbacks";
import { StatTile } from "@/components/StatTile";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { toCustody } from "@/lib/custody";
import { formatIST, pct } from "@/lib/format";

export default function CommandCentrePage() {
  const { user } = useAuth();
  const canSeeLedger = user?.role === "investigator" || user?.role === "admin";
  const summary = useSummary();
  const packets = usePackets();
  const events = useLedger({ order: "desc", limit: 5 }, canSeeLedger);
  const s = summary.data;
  const lc = s?.leak_clock;
  const list = packets.data?.packets ?? [];
  const custody = useMemo(
    () => (packets.data ? toCustody(list, new Date(packets.data.now)) : null),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [packets.data],
  );
  const attention = list.filter((p) => p.status === "alert");
  const onRoad = custody?.items.filter((i) => i.estimated).length ?? 0;

  return (
    <>
      <BentoGrid template="hub">
        <Tile area="title" label="Command Centre">
          <TileLabel>Command Centre</TileLabel>
          <h1 className="display text-[1.75rem] md:text-display-lg">Exam desk</h1>
          <p className="mt-2 text-umber">Custody, alerts and leaks for today&apos;s paper.</p>
          <div className="mt-6">
            {summary.isLoading ? (
              <LoadingTile className="h-20" />
            ) : (
              <StatTile
                label="Leak Clock"
                value={lc?.minutes ?? "—"}
                unit={lc?.minutes != null ? "min" : undefined}
                sub={
                  lc?.first_seen_at
                    ? `First sighting ${formatIST(lc.first_seen_at)}; first lead ${formatIST(lc.first_lead_at)}`
                    : "No leak sighted. The clock starts at the first sighting."
                }
              />
            )}
          </div>
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Custody chain">
          {custody && custody.sites.length > 0 ? (
            <Scene3D
              scene="custody"
              props={{ sites: custody.sites, items: custody.items }}
              label={`Custody chain: ${list.length} packets, ${attention.length} with an urgent alert`}
              fallback={<CustodyFallback />}
            />
          ) : (
            <div className="absolute inset-0">
              <CustodyFallback />
            </div>
          )}
          <div className="absolute left-4 top-4 text-micro uppercase tracking-[0.12em] text-umber">
            Press → warehouse → centres
          </div>
          <div className="absolute bottom-4 left-4 right-4 flex flex-wrap items-center gap-2">
            {s &&
              (s.counts.alerts_red > 0 ? (
                <StatusChip tone="red" size="md" label={`${s.counts.alerts_red} red alerts open`} />
              ) : (
                <StatusChip tone="ok" size="md" label="No red alerts open" />
              ))}
            {onRoad > 0 && <StatusChip tone="info" label={`${onRoad} containers on the road`} />}
            <span className="rounded-full bg-paper-50/90 px-2.5 py-0.5 text-xs text-umber">
              Positions between scans are estimated
            </span>
          </div>
        </Tile>

        <Tile area="card" label="Live alerts">
          <TileLabel>Live alerts</TileLabel>
          {summary.error ? (
            <ErrorState error={summary.error} onRetry={() => summary.refetch()} />
          ) : summary.isLoading ? (
            <LoadingTile className="h-32" />
          ) : (
            <AlertFeed alerts={s?.latest_alerts ?? []} compact max={4} />
          )}
        </Tile>

        <Tile area="text" label="Counts">
          <TileLabel>Right now</TileLabel>
          {s ? (
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3">
              {(
                [
                  ["Red alerts", s.counts.alerts_red],
                  ["Amber alerts", s.counts.alerts_amber],
                  ["In transit", s.counts.packets_in_transit],
                  ["Opened", s.counts.packets_opened],
                  ["Leaks today", s.counts.leaks_today],
                  [
                    "Worst insider exposure",
                    s.worst_exposure_pct != null ? pct(s.worst_exposure_pct, 1) : "Not compiled",
                  ],
                ] as const
              ).map(([k, v]) => (
                <div key={k}>
                  <dt className="text-xs text-umber">{k}</dt>
                  <dd className="text-xl font-medium tabular-nums">{v}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <LoadingTile className="h-28" />
          )}
        </Tile>

        <Tile area="media" label="Needs attention">
          <TileLabel>Needs attention</TileLabel>
          {attention.length === 0 ? (
            <EmptyState title="Every packet in order" />
          ) : (
            <ul className="flex flex-col gap-1.5 text-sm">
              {attention.slice(0, 5).map((p) => (
                <li key={p.packet_id} className="flex items-center gap-2">
                  <StatusMark tone="red" className="text-ink" />
                  <Link
                    to={`/sealchain?packet=${p.packet_id}`}
                    className="font-mono underline-offset-2 hover:underline"
                  >
                    {p.packet_id}
                  </Link>
                  <span className="truncate text-umber">{p.centre_id}</span>
                </li>
              ))}
              {attention.length > 5 && (
                <li className="text-xs text-umber">and {attention.length - 5} more</li>
              )}
            </ul>
          )}
        </Tile>

        <Tile area="body" label="Latest ledger events">
          <TileLabel>Latest ledger events</TileLabel>
          {!canSeeLedger ? (
            <EmptyState title="Ledger is for investigators and HQ" />
          ) : events.data?.events.length ? (
            <ol className="flex flex-col gap-2 text-sm">
              {events.data.events.map((e) => (
                <li key={e.seq} className="flex items-center gap-2">
                  <span className="w-10 shrink-0 font-mono text-xs text-umber">#{e.seq}</span>
                  <CodeText>{e.type}</CodeText>
                  <span className="ml-auto shrink-0 font-mono text-xs text-umber">
                    {formatIST(e.at)}
                  </span>
                </li>
              ))}
            </ol>
          ) : (
            <LoadingTile className="h-24" />
          )}
        </Tile>

        <Tile area="cta" stickyMobile label="Actions">
          <div className="flex h-full flex-col justify-end gap-2 md:flex-row md:items-end xl:flex-col xl:items-stretch">
            <ButtonLink to="/sealchain" variant="primary" full>
              Open the custody map
            </ButtonLink>
            {canSeeLedger && (
              <ButtonLink to="/ledger" variant="secondary" full className="max-md:hidden">
                Ledger Explorer
              </ButtonLink>
            )}
          </div>
        </Tile>
      </BentoGrid>
      <WorkArea title="Identity requests">
        <p className="mb-3 max-w-prose text-sm text-umber">
          Screens show codes, never names. Seeing who is behind a code needs a written reason and
          two officials&apos; approval; every request, decision and view goes on the ledger.
        </p>
        <RevealList />
      </WorkArea>
    </>
  );
}
