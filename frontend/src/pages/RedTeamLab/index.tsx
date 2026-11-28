/**
 * Red Team Lab (guide module 8). Owner: P3. Template: atlas.
 * Attack our own copies and booklets, see which ID layers survive and whether
 * attribution held, run Monte Carlo and calibrate the lead threshold. Every number
 * here comes from our own Red Team runs.
 * Data: GET /redteam/attacks, POST /redteam/attack, POST /redteam/montecarlo,
 * POST /redteam/calibrate, GET /redteam/runs.
 */
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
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
import { useBlobUrl } from "@/api/files";
import {
  useAttacks,
  useCalibrate,
  useMonteCarlo,
  useRunAttack,
  useRuns,
  type AttackOut,
  type MonteCarloOut,
} from "@/api/redteam";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { NoticeBanner } from "@/components/NoticeBanner";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { AttackFallback } from "@/components/SceneFallbacks";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { BASELINES, OURS, chartTheme } from "@/components/chartTheme";
import { cn } from "@/lib/cn";
import { formatIST, pct } from "@/lib/format";

const INSIDERS = [
  "T-07",
  "T-01",
  "T-02",
  "T-05",
  ...Array.from({ length: 10 }, (_, i) => `S-${String(i + 1).padStart(2, "0")}`),
];
const LAYERS: [keyof AttackOut["layers_survived"], string][] = [
  ["variants", "Question versions"],
  ["option_order", "Option order"],
  ["decoy", "Decoy"],
  ["qr", "Signed QR"],
  ["order_set", "Set order"],
  ["typography", "Typography pattern"],
  ["trustmark", "Invisible watermark"],
];
// layers that only exist on candidate booklets
const BOOKLET_ONLY = new Set(["qr", "order_set", "typography", "trustmark"]);

function histogram(mc: MonteCarloOut) {
  const all = [...mc.distributions.planted_source, ...mc.distributions.others].filter((x) =>
    Number.isFinite(x),
  );
  if (!all.length) return [];
  const lo = Math.floor(Math.min(...all));
  const hi = Math.ceil(Math.max(...all));
  const step = Math.max(1, Math.ceil((hi - lo) / 14));
  const bins: { bin: string; source: number; others: number }[] = [];
  for (let b = lo; b < hi + step; b += step) bins.push({ bin: `${b}`, source: 0, others: 0 });
  const put = (x: number, k: "source" | "others") => {
    const i = Math.min(bins.length - 1, Math.max(0, Math.floor((x - lo) / step)));
    bins[i]![k] += 1;
  };
  mc.distributions.planted_source.forEach((x) => put(x, "source"));
  mc.distributions.others.forEach((x) => put(x, "others"));
  return bins;
}

export default function RedTeamLabPage() {
  const { user } = useAuth();
  const attacks = useAttacks();
  const runs = useRuns();
  const run = useRunAttack();
  const mc = useMonteCarlo();
  const cal = useCalibrate();
  const [attack, setAttack] = useState("handwrite");
  const [kind, setKind] = useState<"insider_copy" | "booklet">("insider_copy");
  const [who, setWho] = useState("T-07");
  const [booklet, setBooklet] = useState(7731);
  const [seed, setSeed] = useState(1);
  const info = attacks.data?.find((a) => a.name === attack);
  const res = run.data;
  const art = useBlobUrl(
    res?.artifact_url && !res.artifact_url.endsWith(".txt") ? res.artifact_url : null,
  );
  const canTarget = info?.targets.includes(kind) ?? true;

  const fire = () => {
    run.mutate({
      attack,
      target: kind === "insider_copy" ? { kind, user_code: who } : { kind, booklet_id: booklet },
      seed,
    });
    setSeed((s) => s + 1);
  };

  const mcRows = useMemo(() => {
    const latest = new Map<string, Record<string, number>>();
    for (const r of runs.data ?? []) {
      if (r.kind !== "montecarlo") continue;
      const a = String(r.params.attack);
      if (!latest.has(a)) latest.set(a, r.result as Record<string, number>);
    }
    return [...latest.entries()].map(([a, v]) => ({
      attack: attacks.data?.find((x) => x.name === a)?.label ?? a,
      "Top lead correct": Math.round((v.top1_accuracy ?? 0) * 100),
      Inconclusive: Math.round((v.inconclusive_rate ?? 0) * 100),
      "False lead": Math.round((v.false_lead_rate ?? 0) * 1000) / 10,
      n: v.n ?? 0,
    }));
  }, [runs.data, attacks.data]);
  const lastCal = (runs.data ?? []).find((r) => r.kind === "calibrate");
  const hist = mc.data ? histogram(mc.data) : [];

  return (
    <>
      <BentoGrid template="atlas">
        <Tile area="title" label="Red Team Lab">
          <TileLabel>Red Team Lab</TileLabel>
          <h1 className="display text-[1.5rem] md:text-display-md">Attack our own paper</h1>
          <p className="mt-2 text-sm text-umber">
            Like a crash test: transform a copy the way a leaker would, then see what still points
            back to it.
          </p>
          <div className="mt-4 flex flex-col gap-2 text-sm">
            <label>
              Attack
              <select
                value={attack}
                onChange={(e) => setAttack(e.target.value)}
                className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2 md:h-9"
              >
                {(attacks.data ?? []).map((a) => (
                  <option key={a.name} value={a.name}>
                    {a.label}
                  </option>
                ))}
              </select>
            </label>
            {info && <p className="text-xs text-umber">{info.description}</p>}
            <div className="grid grid-cols-2 gap-2">
              <label>
                Target
                <select
                  value={kind}
                  onChange={(e) => setKind(e.target.value as typeof kind)}
                  className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2 md:h-9"
                >
                  <option value="insider_copy">Insider copy</option>
                  <option value="booklet">Candidate booklet</option>
                </select>
              </label>
              {kind === "insider_copy" ? (
                <label>
                  Whose copy
                  <select
                    value={who}
                    onChange={(e) => setWho(e.target.value)}
                    className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2 font-mono md:h-9"
                  >
                    {INSIDERS.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </label>
              ) : (
                <label>
                  Booklet no.
                  <input
                    type="number"
                    value={booklet}
                    onChange={(e) => setBooklet(+e.target.value)}
                    className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2 font-mono md:h-9"
                  />
                </label>
              )}
            </div>
          </div>
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Attack">
          <Scene3D
            scene="attack"
            props={{
              attack: run.isPending || res ? attack : "none",
              phase: `${seed}`,
              survived: res?.layers_survived,
            }}
            label={`The copy as the ${info?.label ?? attack} attack is applied`}
            fallback={<AttackFallback />}
          />
          <div className="absolute left-4 top-4 flex flex-wrap gap-2">
            <StatusChip tone="neutral" size="md" label={info?.label ?? "Choose an attack"} />
            {run.isPending && (
              <StatusChip
                tone="info"
                size="md"
                label={info?.slow ? "Applying and reading (OCR)…" : "Applying…"}
              />
            )}
          </div>
          {res && (
            <AnimatePresence>
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="absolute bottom-4 left-4 right-4 flex flex-wrap gap-2"
              >
                <StatusChip
                  tone={res.attribution_held ? "ok" : "amber"}
                  size="md"
                  label={res.attribution_held ? "Attribution held" : "Attribution did not hold"}
                />
                {res.verdict && (
                  <span className="rounded-full bg-paper-50/90 px-3 py-1 text-sm">
                    {res.matched} questions matched · verdict {res.verdict.replace(/_/g, " ")}
                  </span>
                )}
              </motion.div>
            </AnimatePresence>
          )}
        </Tile>

        <Tile area="card" label="Layers survived">
          <TileLabel>Layers survived</TileLabel>
          {res ? (
            <ul className="flex flex-col gap-1.5 text-sm">
              {LAYERS.map(([k, label], i) => (
                <motion.li
                  key={k}
                  initial={{ opacity: 0, x: -6 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.06 }}
                  className="flex items-center gap-2"
                >
                  <StatusMark tone={res.layers_survived[k] ? "ok" : "neutral"} />
                  <span>{label}</span>
                  <span className="ml-auto text-xs text-umber">
                    {res.layers_survived[k]
                      ? "survived"
                      : k === "trustmark"
                        ? "not installed in this build"
                        : res.planted.length > 0 && BOOKLET_ONLY.has(k)
                          ? "booklets only"
                          : "lost"}
                  </span>
                </motion.li>
              ))}
            </ul>
          ) : (
            <EmptyState title="Run an attack" />
          )}
        </Tile>

        <Tile area="text" label="Attribution">
          <TileLabel>Did attribution hold?</TileLabel>
          <NoticeBanner className="mb-2" />
          {res ? (
            <div className="text-sm">
              <p>
                Planted source:{" "}
                <span className="font-mono">
                  {res.planted.join(" + ") || (kind === "booklet" ? `booklet ${booklet}` : "—")}
                </span>
              </p>
              {res.top ? (
                <p className="mt-1">
                  Top of the ranking: <span className="font-mono">{res.top.user_code}</span>, log10
                  LR {res.top.log10_lr.toFixed(2)} (
                  {res.top.status === "lead" ? "lead, needs second evidence" : "inconclusive"})
                </p>
              ) : (
                <p className="mt-1">{res.note}</p>
              )}
              {res.leak_id && (
                <Link
                  to={`/forensics?leak=${res.leak_id}`}
                  className="mt-2 inline-block underline underline-offset-2"
                >
                  Open the result in the Forensic Lab
                </Link>
              )}
            </div>
          ) : (
            <p className="text-sm text-umber">
              A held result means the planted source ranks first as a lead, or the booklet still
              decodes.
            </p>
          )}
        </Tile>

        <Tile area="cta" variant="dark" label="Run">
          <Button
            variant="secondary"
            size="lg"
            full
            disabled={!canTarget}
            loading={run.isPending}
            onClick={fire}
          >
            Run attack
          </Button>
          {!canTarget && (
            <p className="mt-2 text-xs text-paper/80">This attack does not apply to a booklet.</p>
          )}
          <Button
            variant="ghost"
            full
            className="mt-2 border-paper/30 text-paper hover:bg-paper/10"
            disabled={attack === "edit_log"}
            loading={mc.isPending}
            onClick={() => mc.mutate({ attack, n: info?.slow ? 20 : 120, seed })}
          >
            Monte Carlo ({info?.slow ? 20 : 120} runs)
          </Button>
          {run.error && <p className="mt-2 text-sm text-paper">{(run.error as Error).message}</p>}
        </Tile>
      </BentoGrid>

      <WorkArea title="Before and after">
        {run.isPending ? (
          <LoadingTile className="h-48" label="Running the attack" />
        ) : res ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <h3 className="mb-2 text-sm font-medium">What the attacker made · {res.note}</h3>
              {art.url ? (
                <img
                  src={art.url}
                  alt="The attacked artifact"
                  className="max-h-[28rem] w-full rounded-lg border border-ink/10 object-contain"
                />
              ) : (
                <pre className="max-h-[28rem] overflow-auto whitespace-pre-wrap rounded-lg bg-paper p-3 font-mono text-xs">
                  {res.preview_text}
                </pre>
              )}
            </div>
            <div>
              <h3 className="mb-2 text-sm font-medium">What LeakRadar read</h3>
              <pre className="max-h-[28rem] overflow-auto whitespace-pre-wrap rounded-lg bg-paper p-3 font-mono text-xs text-umber">
                {res.preview_text || "—"}
              </pre>
            </div>
          </div>
        ) : run.error ? (
          <ErrorState error={run.error} />
        ) : (
          <EmptyState title="Nothing attacked yet" />
        )}
      </WorkArea>

      <WorkArea
        title="Monte Carlo"
        actions={
          user?.role === "admin" && (
            <Button
              variant="secondary"
              size="sm"
              loading={cal.isPending}
              onClick={() => cal.mutate({ n: 400, target_false_lead_rate: 0.001, seed })}
            >
              Recalibrate threshold
            </Button>
          )
        }
      >
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div>
            <h3 className="mb-2 text-sm font-medium">Latest run per attack (%)</h3>
            {mcRows.length ? (
              <>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={mcRows} margin={{ left: 0, right: 8, top: 4, bottom: 4 }}>
                      <CartesianGrid {...chartTheme.grid} vertical={false} />
                      <XAxis
                        dataKey="attack"
                        {...chartTheme.axis}
                        interval={0}
                        angle={-20}
                        textAnchor="end"
                        height={60}
                      />
                      <YAxis domain={[0, 100]} unit="%" {...chartTheme.axis} />
                      <Tooltip {...chartTheme.tooltip} />
                      <Legend {...chartTheme.legend} />
                      <Bar dataKey="Top lead correct" fill={OURS} radius={[4, 4, 0, 0]} />
                      <Bar dataKey="Inconclusive" fill={BASELINES[1]} radius={[4, 4, 0, 0]} />
                      <Bar dataKey="False lead" fill="#290907" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <p className="text-xs text-umber">
                  {chartTheme.simulationCaption}:{" "}
                  {mcRows.map((r) => `${r.attack} n=${r.n}`).join(", ")}. False leads:{" "}
                  {mcRows.every((r) => r["False lead"] === 0)
                    ? "none"
                    : mcRows.map((r) => `${r.attack} ${r["False lead"]}%`).join(", ")}
                  .
                </p>
              </>
            ) : (
              <EmptyState title="No Monte Carlo runs yet" />
            )}
          </div>
          <div>
            <h3 className="mb-2 text-sm font-medium">
              {mc.data
                ? `Evidence scores, ${mc.data.n} ${attacks.data?.find((a) => a.name === mc.data!.attack)?.label ?? ""} runs`
                : "Evidence scores (run Monte Carlo)"}
            </h3>
            {mc.isPending ? (
              <LoadingTile className="h-64" label="Simulating" />
            ) : mc.data ? (
              <>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={hist} margin={{ left: 0, right: 8, top: 4, bottom: 4 }}>
                      <CartesianGrid {...chartTheme.grid} vertical={false} />
                      <XAxis
                        dataKey="bin"
                        {...chartTheme.axis}
                        label={{
                          value: "log10 LR",
                          position: "insideBottom",
                          offset: -2,
                          fill: "#57473A",
                          fontSize: 11,
                        }}
                      />
                      <YAxis {...chartTheme.axis} />
                      <Tooltip {...chartTheme.tooltip} />
                      <Legend {...chartTheme.legend} />
                      <Bar dataKey="source" name="Planted source" fill={OURS} />
                      <Bar dataKey="others" name="Everyone else" fill={BASELINES[0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <p className="text-xs text-umber">
                  {chartTheme.simulationCaption}. Top lead correct{" "}
                  {pct(mc.data.top1_accuracy * 100)}, false leads{" "}
                  {pct(mc.data.false_lead_rate * 100, 1)}, inconclusive{" "}
                  {pct(mc.data.inconclusive_rate * 100)}; threshold log10 LR {mc.data.tau_log10}.
                  Took {mc.data.seconds} s.
                </p>
              </>
            ) : (
              <EmptyState title="Pick an attack and run Monte Carlo" />
            )}
          </div>
        </div>
        <div
          className={cn(
            "mt-4 rounded-xl border border-ink/10 p-3 text-sm",
            cal.data && "border-moss",
          )}
        >
          {cal.data ? (
            <>
              Threshold now log10 LR {cal.data.tau_log10}: innocent insiders crossed it{" "}
              {pct(cal.data.achieved_false_lead_rate * 100, 2)} of the time in{" "}
              {cal.data.innocent_samples} simulated cases; the planted source crossed it{" "}
              {pct(cal.data.planted_above_tau * 100)}.
            </>
          ) : lastCal ? (
            <>
              Threshold log10 LR {String(lastCal.result.tau_log10)}, calibrated{" "}
              {formatIST(lastCal.created_at)} on {String(lastCal.result.innocent_samples)} simulated
              innocent cases (false-lead rate{" "}
              {pct(Number(lastCal.result.achieved_false_lead_rate) * 100, 2)}).
            </>
          ) : (
            "The lead threshold has not been calibrated yet."
          )}
        </div>
      </WorkArea>
    </>
  );
}
