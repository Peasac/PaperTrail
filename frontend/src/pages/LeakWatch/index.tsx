/**
 * LeakWatch (guide module 10). Owner: P3. Template: ledger.
 * Items from our own test Telegram channel, the simulated public feed and the tipline,
 * each read by LeakRadar. The feed polls every 5 seconds.
 * Data: GET /watch/feed, GET /watch/status, POST /watch/run, GET /leaks/{id}.
 */
import { useMemo } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "@/auth/AuthProvider";
import { useBlobUrl } from "@/api/files";
import { useLeak, useRunWatch, useWatchFeed, useWatchStatus, type LeakSummary } from "@/api/radar";
import { useSummary } from "@/api/platform";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { DataTable, type Column } from "@/components/DataTable";
import { EmptyState, LoadingTile } from "@/components/States";
import { StatTile } from "@/components/StatTile";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { formatIST } from "@/lib/format";
import { verdictTone } from "@/lib/status";

const SOURCE_LABEL: Record<string, string> = {
  feed: "Public feed",
  telegram: "Our Telegram channel",
  tipline: "Tipline",
  upload: "Upload",
};

function sourceName(ref?: string | null) {
  if (!ref) return "—";
  const [platform, rest] = ref.split(":");
  return rest ? `${rest.split("/")[0]} (${platform})` : ref;
}

const columns: Column<LeakSummary>[] = [
  {
    key: "at",
    header: "First seen",
    render: (l) => <span className="tabular-nums">{formatIST(l.first_seen_at)}</span>,
  },
  {
    key: "src",
    header: "Where",
    render: (l) => (
      <span className="text-sm">
        {SOURCE_LABEL[l.source] ?? l.source} · {sourceName(l.source_ref)}
      </span>
    ),
  },
  {
    key: "verdict",
    header: "Verdict",
    render: (l) =>
      l.status === "processing" ? (
        <StatusChip tone="info" label="Reading…" />
      ) : l.verdict ? (
        <StatusChip tone={verdictTone[l.verdict.label] ?? "neutral"} label={l.verdict.label_text} />
      ) : (
        <StatusChip tone="neutral" label={l.status} />
      ),
  },
  {
    key: "n",
    header: "Matched",
    render: (l) => <span className="tabular-nums">{l.matched_count}</span>,
  },
  {
    key: "open",
    header: "",
    render: (l) => (
      <Link to={`/forensics?leak=${l.leak_id}`} className="text-sm underline underline-offset-2">
        Open in Forensic Lab
      </Link>
    ),
  },
];

export default function LeakWatchPage() {
  const { user } = useAuth();
  const feed = useWatchFeed();
  const status = useWatchStatus();
  const run = useRunWatch();
  const summary = useSummary();
  const items = useMemo(() => feed.data ?? [], [feed.data]);
  const latestReal = items.find((i) => i.verdict?.label === "real") ?? null;
  const latest = useLeak(latestReal?.leak_id ?? null);
  const img = useBlobUrl(latest.data?.file_url);
  const today = useMemo(() => {
    const d = new Date().toDateString();
    return items.filter((i) => new Date(i.first_seen_at).toDateString() === d);
  }, [items]);
  const real = items.filter((i) => i.verdict?.label === "real").length;
  const lc = summary.data?.leak_clock;

  return (
    <>
      <BentoGrid template="ledger">
        <Tile area="title" label="LeakWatch">
          <TileLabel>LeakWatch</TileLabel>
          <h1 className="display text-[1.5rem] md:text-display-md">Watching for the paper</h1>
          <p className="mt-2 max-w-prose text-umber">
            Our own test channel, a public feed and the tipline. Every item is read, matched and
            dated by when it appeared.
          </p>
          <div className="mt-5 grid grid-cols-3 gap-4">
            <StatTile size="md" label="Items" value={items.length} sub={`${today.length} today`} />
            <StatTile size="md" label="Real matches" value={real} />
            <StatTile
              size="md"
              label="Leak Clock"
              value={lc?.minutes ?? "—"}
              unit={lc?.minutes != null ? "min" : undefined}
              sub="first sighting to first lead"
            />
          </div>
        </Tile>

        <Tile area="hero" variant="dark" bleed label="Latest real match">
          {latestReal && latest.data ? (
            <div className="relative grid h-full grid-cols-1 gap-4 p-5 md:grid-cols-[1.1fr_1fr] md:p-6">
              <div className="relative min-h-48 overflow-hidden rounded-xl bg-paper/10">
                {img.url && (
                  <img
                    src={img.url}
                    alt="Latest item that matched our paper"
                    className="absolute inset-0 size-full object-contain"
                  />
                )}
                <motion.div
                  aria-hidden
                  className="absolute inset-x-0 h-16 bg-gradient-to-b from-transparent via-steel/40 to-transparent"
                  initial={{ top: "-20%" }}
                  animate={{ top: ["-20%", "110%"] }}
                  transition={{ duration: 2.4, repeat: 1, ease: "easeInOut" }}
                />
              </div>
              <div className="flex flex-col gap-2 text-paper">
                <StatusChip
                  tone="red"
                  size="md"
                  label={latest.data.verdict?.label_text ?? "Real"}
                />
                <p className="text-sm text-paper/85">{latest.data.verdict?.reason}</p>
                <dl className="mt-1 grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
                  <dt className="text-paper/60">Posted</dt>
                  <dd>{latest.data.posted_at ? formatIST(latest.data.posted_at) : "—"}</dd>
                  <dt className="text-paper/60">Seen by us</dt>
                  <dd>{formatIST(latest.data.first_seen_at)}</dd>
                  <dt className="text-paper/60">Where</dt>
                  <dd className="truncate">{sourceName(latest.data.source_ref)}</dd>
                  <dt className="text-paper/60">Questions</dt>
                  <dd>{latest.data.matches.length} matched</dd>
                  {latest.data.booklet && (
                    <>
                      <dt className="text-paper/60">Booklet</dt>
                      <dd>
                        {latest.data.booklet.booklet_id} · set {latest.data.booklet.set_code} ·{" "}
                        {latest.data.booklet.centre_id} room {latest.data.booklet.room}
                      </dd>
                      <dt className="text-paper/60">Envelope</dt>
                      <dd className="font-mono">{latest.data.booklet.envelope_id}</dd>
                    </>
                  )}
                </dl>
                <Link
                  to={`/forensics?leak=${latestReal.leak_id}`}
                  className="mt-auto text-sm text-paper underline underline-offset-2"
                >
                  Open in Forensic Lab
                </Link>
              </div>
            </div>
          ) : (
            <div className="flex h-full items-center justify-center p-6 text-paper/80">
              {feed.isLoading ? <LoadingTile className="h-24 w-full" /> : "No real match so far."}
            </div>
          )}
        </Tile>

        <Tile area="card" label="Latest verdicts">
          <TileLabel>Latest verdicts</TileLabel>
          <ul className="flex flex-col gap-1.5">
            <AnimatePresence initial={false}>
              {items.slice(0, 6).map((l) => (
                <motion.li
                  key={l.leak_id}
                  layout
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  className="flex items-center gap-2 text-sm"
                >
                  <StatusMark
                    tone={
                      l.status === "processing"
                        ? "info"
                        : (verdictTone[l.verdict?.label ?? "inconclusive"] ?? "neutral")
                    }
                  />
                  <span className="whitespace-nowrap tabular-nums text-umber">
                    {formatIST(l.posted_at ?? l.first_seen_at)}
                  </span>
                  <span className="truncate">{sourceName(l.source_ref)}</span>
                  <span className="ml-auto shrink-0 text-xs">
                    {l.verdict?.label_text ?? "Reading…"}
                  </span>
                </motion.li>
              ))}
            </AnimatePresence>
            {!items.length && <EmptyState title="Nothing seen yet" />}
          </ul>
        </Tile>

        <Tile area="text" label="Sources">
          <TileLabel>Sources</TileLabel>
          {status.data ? (
            <>
              <ul className="flex flex-col gap-1.5 text-sm">
                {status.data.sources.map((s) => (
                  <li key={s.name} className="flex items-start gap-2">
                    <StatusMark tone={s.ok ? "ok" : "amber"} className="mt-1" />
                    <div className="min-w-0">
                      <div className="font-medium">{SOURCE_LABEL[s.name] ?? s.name}</div>
                      <div className="text-xs text-umber">{s.ok ? "Working" : s.last_error}</div>
                    </div>
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-umber">
                Checks every {status.data.interval_minutes} min
                {status.data.exam_day_mode ? " (exam-day mode)" : ""}. Last run{" "}
                {status.data.last_run_at ? formatIST(status.data.last_run_at) : "never"}. Public
                content and voluntary tips only.
              </p>
            </>
          ) : (
            <LoadingTile className="h-24" />
          )}
        </Tile>

        <Tile area="cta" variant="dark" stickyMobile label="Actions">
          {user?.role === "admin" ? (
            <>
              <Button
                variant="secondary"
                size="lg"
                full
                loading={run.isPending}
                onClick={() => run.mutate(undefined)}
              >
                Check sources now
              </Button>
              {run.data && (
                <p className="mt-2 text-sm text-paper/85">
                  {run.data.fetched} new posts, {run.data.new_items} worth checking.
                </p>
              )}
            </>
          ) : (
            <p className="text-sm text-paper/85">
              HQ runs the sources; new items appear here within seconds.
            </p>
          )}
          <a
            href="/tip"
            target="_blank"
            rel="noreferrer"
            className="mt-3 block text-center text-sm text-paper/80 underline underline-offset-2"
          >
            Open the public tipline
          </a>
        </Tile>
      </BentoGrid>

      <WorkArea title="Feed">
        {feed.data ? (
          <DataTable
            columns={columns}
            rows={items}
            rowKey={(l) => l.leak_id}
            caption="Items seen by LeakWatch"
            empty={<EmptyState title="Nothing seen yet" />}
          />
        ) : (
          <LoadingTile className="h-40" />
        )}
      </WorkArea>
    </>
  );
}
