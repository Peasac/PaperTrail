/** Command Centre (HQ). Owner: P1. Data: GET /summary (polls every 5 s), GET /ledger. */
import { Link } from "react-router-dom";
import { ArrowRight, Map as MapIcon, ScrollText } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useSummary } from "@/api/platform";
import { useLedger } from "@/api/ledger";
import { BentoGrid, Tile, TileLabel } from "@/components/Bento";
import { AlertFeed } from "@/components/Alerts";
import { ButtonLink } from "@/components/Button";
import { CodeText } from "@/components/Codes";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { EnvelopeFallback } from "@/components/SceneFallbacks";
import { StatTile } from "@/components/StatTile";
import { StatusChip } from "@/components/StatusChip";
import { formatIST, pct } from "@/lib/format";

export default function CommandCentrePage() {
  const { user } = useAuth();
  const canSeeLedger = user?.role === "investigator" || user?.role === "admin";
  const summary = useSummary();
  const events = useLedger({ order: "desc", limit: 5 }, canSeeLedger);
  const s = summary.data;
  const red = s?.counts.alerts_red ?? 0;
  const lc = s?.leak_clock;

  return (
    <BentoGrid>
      <Tile area="title" label="Command Centre">
        <TileLabel>Command Centre</TileLabel>
        <h1 className="display text-[1.75rem] md:text-display-lg">Exam desk</h1>
        <p className="mt-2 text-umber">Live custody, alerts and leaks for today&apos;s paper.</p>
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

      <Tile area="hero" variant="mist" bleed label="Seal status">
        <Scene3D
          scene="envelope"
          props={{ alert: red > 0 }}
          label={
            red > 0 ? "Sealed envelope with an urgent alert" : "Sealed envelope, all seals intact"
          }
          fallback={<EnvelopeFallback alert={red > 0} />}
        />
        <div className="absolute bottom-4 left-4 right-4 flex flex-wrap items-center gap-2">
          {s &&
            (red > 0 ? (
              <StatusChip
                tone="red"
                size="md"
                label={`${red} red alert${red === 1 ? "" : "s"} open`}
              />
            ) : (
              <StatusChip tone="ok" size="md" label="No red alerts open" />
            ))}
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
                  s.worst_exposure_pct != null ? pct(s.worst_exposure_pct) : "Not compiled",
                ],
              ] as const
            ).map(([k, v]) => (
              <div key={k}>
                <dt className="text-xs text-umber">{k}</dt>
                <dd className="text-2xl font-medium tabular-nums">{v}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <LoadingTile className="h-28" />
        )}
      </Tile>

      <Tile area="media" label="Map">
        <TileLabel>Custody map</TileLabel>
        <Link
          to="/sealchain"
          className="group flex items-center gap-3 rounded-xl bg-mist/60 p-3 hover:bg-mist"
        >
          <MapIcon aria-hidden className="size-8 shrink-0 text-umber" />
          <span className="text-sm">
            Every packet on its route, live.
            <span className="mt-0.5 flex items-center gap-1 font-medium">
              Open map{" "}
              <ArrowRight
                aria-hidden
                className="size-4 transition-transform group-hover:translate-x-0.5"
              />
            </span>
          </span>
        </Link>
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
          <ButtonLink to="/sealchain" variant="primary" icon={MapIcon} full>
            Open SealChain map
          </ButtonLink>
          {canSeeLedger && (
            <ButtonLink
              to="/ledger"
              variant="secondary"
              icon={ScrollText}
              full
              className="max-md:hidden"
            >
              Ledger Explorer
            </ButtonLink>
          )}
        </div>
      </Tile>
    </BentoGrid>
  );
}
