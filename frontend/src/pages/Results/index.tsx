/**
 * Results (guide section 15). Owner: P3. Template: hub.
 * Every measure we report, computed from our own runs and labelled as such:
 * exposure, attribution per channel, false leads at the threshold, feed verdicts,
 * Phoenix rebuilds, ledger tamper detection, SealChain flags, booklet decoding,
 * LeakWatch latency and the Leak Clock.
 * Data: GET /results (polled while running), POST /results/run.
 */
import { motion } from "framer-motion";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "@/auth/AuthProvider";
import { useResults, useRunResults, type Rate } from "@/api/redteam";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { DataTable } from "@/components/DataTable";
import { EngineLine } from "@/components/EngineLine";
import { EmptyState, LoadingTile } from "@/components/States";
import { StatTile } from "@/components/StatTile";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { BASELINES, OURS, chartTheme } from "@/components/chartTheme";
import { formatIST, pct } from "@/lib/format";

const SEAL_LABELS: Record<string, string> = {
  wrong_place: "Scanned in the wrong place",
  duplicate_qr: "Same seal in two places",
  opened_early: "Opened before its window",
  missed_scan: "Checkpoint passed without a scan",
  vehicle_stopped: "Van parked 20 min on the way",
  off_route: "Van 4 km off its route",
  tracking_lost: "Driver's phone silent 12 min",
};

function RateRow({ label, r, unit }: { label: string; r: Rate; unit: string }) {
  const n = r.cases ?? r.trials ?? 0;
  const hit = r.flagged ?? r.detected ?? r.decoded ?? 0;
  const tone = r.rate >= 1 ? "ok" : r.rate >= 0.8 ? "amber" : "red";
  return (
    <li className="grid grid-cols-[1fr_auto] items-baseline gap-x-3 border-b border-umber/15 py-1.5 text-sm last:border-0">
      <span>{label}</span>
      <span className="flex items-center gap-2 justify-self-end">
        <StatusMark tone={tone} />
        <span className="font-medium tabular-nums">{pct(r.rate * 100)}</span>
      </span>
      <span className="col-span-2 text-xs tabular-nums text-umber">
        {hit} of {n} {unit}
      </span>
    </li>
  );
}

export default function ResultsPage() {
  const { user } = useAuth();
  const res = useResults();
  const run = useRunResults();
  const d = res.data;
  const r = d?.result;
  const canRun = user?.role === "investigator" || user?.role === "admin";
  const channels = (r?.attribution ?? []).map((c) => ({
    name: c.label,
    "Lead on the source": Math.round(c.lead_rate * 100),
    "Source ranked first": Math.round(c.top1_accuracy * 100),
    Inconclusive: Math.round(c.inconclusive_rate * 100),
    n: c.n,
  }));

  return (
    <>
      <BentoGrid template="hub">
        <Tile area="title" label="Results">
          <TileLabel>Results</TileLabel>
          <h1 className="display text-[1.5rem] md:text-display-md">What holds up, measured</h1>
          <p className="mt-2 max-w-prose text-umber">
            Every number here comes from our own Red Team runs against this system, failures
            included. Run them again at any time.
          </p>
          <div className="mt-2">
            {r?.engines ? (
              <>
                <EngineLine engines={r.engines} />
                <p className="text-[11px] text-umber">engines used for the last run</p>
              </>
            ) : (
              <EngineLine />
            )}
          </div>
          {r ? (
            <div className="mt-5 grid grid-cols-2 gap-4">
              <StatTile
                size="md"
                label="Worst insider exposure"
                value={pct(r.exposure.ours, 1)}
                sub={`random ${pct(r.exposure.random, 1)} · newest first ${pct(r.exposure.normal, 1)}`}
              />
              <StatTile
                size="md"
                label="False leads"
                value={r.false_leads.false_leads}
                sub={`in ${r.false_leads.runs} attack runs at log10 LR ${r.false_leads.tau_log10}`}
              />
              <StatTile
                size="md"
                label="Tampered rows caught"
                value={pct(r.ledger.rate * 100)}
                sub={`${r.ledger.detected} of ${r.ledger.trials} edits`}
              />
              <StatTile
                size="md"
                label="Leak Clock"
                value={r.leak_clock.minutes ?? "—"}
                unit={r.leak_clock.minutes != null ? "min" : undefined}
                sub="sighting to first lead"
              />
            </div>
          ) : (
            <div className="mt-5">
              {res.isLoading ? (
                <LoadingTile className="h-24" />
              ) : (
                <EmptyState title="Not measured yet">
                  Run the measurements to fill this page.
                </EmptyState>
              )}
            </div>
          )}
        </Tile>

        <Tile area="hero" label="Attribution by channel">
          <TileLabel>Attribution by channel (%)</TileLabel>
          {channels.length ? (
            <>
              <div className="h-[clamp(16rem,40vh,26rem)]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={channels} margin={{ left: 0, right: 8, top: 4, bottom: 4 }}>
                    <CartesianGrid {...chartTheme.grid} vertical={false} />
                    <XAxis
                      dataKey="name"
                      {...chartTheme.axis}
                      interval={0}
                      angle={-18}
                      textAnchor="end"
                      height={64}
                    />
                    <YAxis domain={[0, 100]} unit="%" {...chartTheme.axis} />
                    <Tooltip {...chartTheme.tooltip} />
                    <Legend {...chartTheme.legend} />
                    <Bar dataKey="Lead on the source" fill={OURS} radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Source ranked first" fill="#73A1B2" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Inconclusive" fill={BASELINES[0]} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <p className="text-xs text-umber">
                {chartTheme.simulationCaption}:{" "}
                {channels.map((c) => `${c.name} n=${c.n}`).join(", ")}. A lead needs log10 LR at
                least {r?.false_leads.tau_log10} and coverage of 80%; otherwise the result is
                inconclusive.
              </p>
              <div className="mt-3">
                <DataTable
                  columns={[
                    { key: "label", header: "Channel", render: (c) => c.label },
                    {
                      key: "n",
                      header: "Runs",
                      render: (c) => <span className="tabular-nums">{c.n}</span>,
                    },
                    {
                      key: "lead",
                      header: "Lead on the source",
                      render: (c) => <span className="tabular-nums">{pct(c.lead_rate * 100)}</span>,
                    },
                    {
                      key: "top",
                      header: "Ranked first",
                      render: (c) => (
                        <span className="tabular-nums">{pct(c.top1_accuracy * 100)}</span>
                      ),
                    },
                    {
                      key: "fl",
                      header: "False lead",
                      render: (c) => (
                        <StatusChip
                          tone={c.false_lead_rate === 0 ? "ok" : "red"}
                          label={pct(c.false_lead_rate * 100)}
                        />
                      ),
                    },
                  ]}
                  rows={r?.attribution ?? []}
                  rowKey={(c) => c.channel}
                  caption="Attribution results per attack channel"
                />
              </div>
            </>
          ) : (
            <EmptyState title="No attribution runs yet" />
          )}
        </Tile>

        <Tile area="card" label="False leads">
          <TileLabel>False leads at the threshold</TileLabel>
          {r ? (
            <div className="text-sm">
              <StatusChip
                tone={r.false_leads.false_leads === 0 ? "ok" : "red"}
                size="md"
                label={
                  r.false_leads.false_leads === 0
                    ? "No innocent insider became a lead"
                    : `${r.false_leads.false_leads} false leads`
                }
              />
              <p className="mt-2">
                Threshold log10 LR {r.false_leads.tau_log10}
                {r.false_leads.calibration
                  ? `, calibrated on ${r.false_leads.calibration.innocent_samples} simulated innocent cases (false-lead rate ${pct(r.false_leads.calibration.achieved_false_lead_rate * 100, 2)}; target under 0.1%).`
                  : "."}
              </p>
            </div>
          ) : (
            <LoadingTile className="h-20" />
          )}
        </Tile>

        <Tile area="text" label="Custody and ledger">
          <TileLabel>Custody and ledger</TileLabel>
          {r ? (
            <ul className="flex flex-col gap-1.5">
              {Object.entries(r.sealchain)
                .filter(([k]) => k !== "trip_false_alarms")
                .map(([k, v]) => (
                  <RateRow key={k} label={SEAL_LABELS[k] ?? k} r={v} unit="flagged" />
                ))}
              {r.sealchain.trip_false_alarms && (
                <li className="flex items-baseline gap-2 text-sm">
                  <StatusMark tone={r.sealchain.trip_false_alarms.flagged ? "red" : "ok"} />
                  <span>Normal drives that raised an alert</span>
                  <span className="ml-auto tabular-nums text-umber">
                    {r.sealchain.trip_false_alarms.flagged} of {r.sealchain.trip_false_alarms.cases}
                  </span>
                </li>
              )}
              <RateRow label="Edited ledger rows" r={r.ledger} unit="caught" />
              {r.ledger.already_broken_at != null && (
                <li className="text-xs text-umber">
                  The live chain was already broken at seq {r.ledger.already_broken_at} (the tamper
                  demo); edits were tested on the {r.ledger.rows} intact rows before it.
                </li>
              )}
              <RateRow
                label="Booklet QR after a chat-app photo"
                r={r.booklet_decode}
                unit="decoded"
              />
              {r.typography && (
                <>
                  <RateRow
                    label="Typography ID after a chat-app photo"
                    r={{ ...r.typography.phone_photo, trials: r.typography.trials }}
                    unit="read"
                  />
                  <RateRow
                    label="Typography ID with the QR cut off"
                    r={{ ...r.typography.qr_cut_off, trials: r.typography.trials }}
                    unit="read"
                  />
                  <li className="text-xs text-umber">
                    Typography named the wrong booklet {r.typography.wrong} times; clean{" "}
                    {pct(r.typography.clean.rate * 100)}, screenshot{" "}
                    {pct(r.typography.screenshot.rate * 100)}.
                  </li>
                </>
              )}
            </ul>
          ) : (
            <LoadingTile className="h-28" />
          )}
        </Tile>

        <Tile area="media" label="Rebuilds and feed">
          <TileLabel>Rebuilds and the feed</TileLabel>
          {r ? (
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
              <div>
                <dt className="text-xs text-umber">Phoenix rebuilds that met every rule</dt>
                <dd className="text-xl font-medium tabular-nums">
                  {pct(r.phoenix.success_rate * 100)}
                </dd>
                <dd className="text-xs text-umber">
                  {r.phoenix.trials} random leaks of 3–{r.phoenix.max_leak} questions
                </dd>
              </div>
              <div>
                <dt className="text-xs text-umber">Time to a valid rebuild</dt>
                <dd className="text-xl font-medium tabular-nums">{r.phoenix.median_ms} ms</dd>
                <dd className="text-xs text-umber">median; slowest {r.phoenix.max_ms} ms</dd>
              </div>
              <div>
                <dt className="text-xs text-umber">Feed verdicts right</dt>
                <dd className="text-xl font-medium tabular-nums">{pct(r.feed.accuracy * 100)}</dd>
                <dd className="text-xs text-umber">
                  {r.feed.correct} of {r.feed.items} posts
                </dd>
              </div>
              <div>
                <dt className="text-xs text-umber">Sighting to HQ alert</dt>
                <dd className="text-xl font-medium tabular-nums">
                  {r.leakwatch.median_seconds != null ? `${r.leakwatch.median_seconds} s` : "—"}
                </dd>
                <dd className="text-xs text-umber">
                  plus up to {r.leakwatch.check_interval_minutes} min between checks
                </dd>
              </div>
            </dl>
          ) : (
            <LoadingTile className="h-28" />
          )}
        </Tile>

        <Tile area="cta" variant="dark" label="Run">
          {d?.running ? (
            <div className="flex items-center gap-3 text-paper">
              <span className="spinner" aria-hidden />
              <span>Measuring… about two minutes (started {formatIST(d.started_at)})</span>
            </div>
          ) : (
            <>
              <Button
                variant="secondary"
                size="lg"
                full
                disabled={!canRun}
                loading={run.isPending}
                onClick={() => run.mutate()}
              >
                Run all measurements
              </Button>
              <p className="mt-2 text-xs text-paper/75">
                {d?.finished_at
                  ? `Last run ${formatIST(d.finished_at)}${r ? `, took ${r.seconds} s` : ""}.`
                  : "Not run yet."}{" "}
                Nothing in the demo data changes.
              </p>
            </>
          )}
        </Tile>
      </BentoGrid>

      <WorkArea title="Feed verdicts, item by item">
        {r ? (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
            <DataTable
              columns={[
                {
                  key: "post",
                  header: "Post",
                  render: (x) => <span className="font-mono">{x.post}</span>,
                },
                { key: "truth", header: "Right answer", render: (x) => x.truth.replace(/_/g, " ") },
                {
                  key: "verdict",
                  header: "LeakRadar said",
                  render: (x) => x.verdict.replace(/_/g, " "),
                },
                {
                  key: "ok",
                  header: "",
                  render: (x) => (
                    <StatusChip tone={x.ok ? "ok" : "red"} label={x.ok ? "Right" : "Wrong"} />
                  ),
                },
              ]}
              rows={r.feed.rows}
              rowKey={(x) => x.post}
              caption="Feed posts checked against their known answer"
            />
          </motion.div>
        ) : (
          <EmptyState title="Not measured yet" />
        )}
      </WorkArea>
    </>
  );
}
