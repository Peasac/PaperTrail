/**
 * Risk Compiler (guide module 2). Owner: P2. Template: hub.
 * Data: GET /papers, GET /papers/{id}, GET /exposure/projections, POST /papers/compile,
 * POST /papers/{id}/approve.
 */
import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ReferenceLine,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "@/auth/AuthProvider";
import { apiFetch, ApiError, type Schemas } from "@/api/client";
import { useGenerateBooklets } from "@/api/dna";
import { useHealth } from "@/api/platform";
import { openPdf } from "@/api/files";
import { useApprove, useCompile, usePaper, usePapers, type CompileOut } from "@/api/compiler";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { DataTable, type Column } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { TowersFallback } from "@/components/SceneFallbacks";
import { StatTile } from "@/components/StatTile";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { BASELINES, OURS, chartTheme } from "@/components/chartTheme";
import { cn } from "@/lib/cn";
import { formatIST, pct } from "@/lib/format";
import { paperTone, ROLE_LABELS } from "@/lib/status";

type PaperQuestion = Schemas["PaperQuestion"];
const TOPIC_MAX = 3;
const BAND: [number, number] = [2.0, 2.6];
const ROLE_ORDER = ["setter", "translator", "printer"];

function useProjections() {
  return useQuery({
    queryKey: ["exposure", "projections"],
    queryFn: () => apiFetch<Schemas["InsiderProjection"][]>("/exposure/projections"),
  });
}

const qColumns: Column<PaperQuestion>[] = [
  {
    key: "code",
    header: "Question",
    render: (q) => <span className="font-mono text-sm">{q.code}</span>,
  },
  { key: "subject", header: "Subject", render: (q) => q.subject },
  { key: "topic", header: "Topic", render: (q) => q.topic, hideOnPhone: true },
  {
    key: "difficulty",
    header: "Difficulty",
    render: (q) => (
      <span
        className="inline-flex items-center gap-1"
        aria-label={`difficulty ${q.difficulty} of 5`}
      >
        {Array.from({ length: 5 }, (_, i) => (
          <span
            key={i}
            className={cn("h-2.5 w-1.5 rounded-sm", i < q.difficulty ? "bg-umber" : "bg-mist")}
          />
        ))}
        <span className="ml-1 text-xs text-umber">{q.difficulty}</span>
      </span>
    ),
  },
  {
    key: "family",
    header: "Family",
    render: (q) => <span className="font-mono text-xs text-umber">{q.family_id}</span>,
    hideOnPhone: true,
  },
  {
    key: "state",
    header: "State",
    render: (q) =>
      q.quarantined ? (
        <StatusChip tone="amber" label="Quarantined" />
      ) : (
        <StatusChip tone="ok" label="Eligible" />
      ),
  },
];

export default function RiskCompilerPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const isOfficial = user?.role === "official";
  const papers = usePapers();
  const [selected, setSelected] = useState<string | null>(null);
  const [lastCompile, setLastCompile] = useState<CompileOut | null>(null);
  const liveCap = useHealth().data?.exposure_cap_pct ?? 35; // ExposureGuard's setting
  const [cap, setCap] = useState(liveCap);
  useEffect(() => setCap(liveCap), [liveCap]);
  const [newShare, setNewShare] = useState(30);
  const [view, setView] = useState<"worst" | "paper">("worst");
  const compile = useCompile();
  const booklets = useGenerateBooklets();
  const [pdfError, setPdfError] = useState<string | null>(null);
  const approve = useApprove();
  const projections = useProjections();

  const list = papers.data ?? [];
  const current = selected ?? list[0]?.id ?? null;
  const paper = usePaper(current);
  const d = paper.data;

  // the towers rise to the worst case, then settle to this paper's real shares
  useEffect(() => {
    if (!d) return;
    setView("worst");
    const t = window.setTimeout(() => setView("paper"), 1100);
    return () => window.clearTimeout(t);
  }, [d?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const towers = useMemo(() => {
    const proj = projections.data ?? [];
    const share = new Map((d?.per_user ?? []).map((u) => [u.user_code, u.exposure_pct]));
    const rows = [...proj].sort(
      (a, b) =>
        ROLE_ORDER.indexOf(a.role) - ROLE_ORDER.indexOf(b.role) ||
        a.user_code.localeCompare(b.user_code),
    );
    const top = Math.max(0, ...rows.map((r) => share.get(r.user_code) ?? 0));
    return rows.map((r) => {
      const paperPct = share.get(r.user_code) ?? 0;
      return {
        code: r.user_code,
        role: r.role,
        worst: r.projected_pct,
        paperPct,
        pct: view === "worst" ? r.projected_pct : paperPct,
        focus: view === "paper" && paperPct === top && top > 0,
      };
    });
  }, [projections.data, d, view]);

  const check = useMemo(() => {
    if (!d) return [];
    const qs = d.questions;
    const perTopic = new Map<string, number>();
    qs.forEach((q) => perTopic.set(q.topic, (perTopic.get(q.topic) ?? 0) + 1));
    const maxTopic = Math.max(0, ...perTopic.values());
    const avg = qs.reduce((a, q) => a + q.difficulty, 0) / Math.max(qs.length, 1);
    const fams = new Set(qs.map((q) => q.family_id)).size;
    const worst = d.worst_exposure_pct ?? 0;
    return [
      {
        rule: "Paper length",
        ok: qs.length === 45,
        value: `${qs.length} questions · ${qs.reduce((a, q) => a + q.marks, 0)} marks`,
      },
      {
        rule: "Topic balance",
        ok: maxTopic <= TOPIC_MAX,
        value: `${perTopic.size} topics, at most ${maxTopic} from one (limit ${TOPIC_MAX})`,
      },
      {
        rule: "Difficulty band",
        ok: avg >= BAND[0] && avg <= BAND[1],
        value: `average ${avg.toFixed(2)} (${BAND[0]}–${BAND[1]})`,
      },
      { rule: "One per family", ok: fams === qs.length, value: `${fams} families` },
      {
        rule: "Exposure cap",
        ok: worst <= liveCap,
        value: `worst insider ${pct(worst, 1)} (cap ${liveCap}%)`,
      },
      {
        rule: "No quarantined items",
        ok: !qs.some((q) => q.quarantined),
        value: `${qs.filter((q) => q.quarantined).length} on paper`,
      },
    ];
  }, [d, liveCap]);

  const chart = useMemo(() => {
    const b =
      lastCompile && lastCompile.paper.id === d?.id
        ? {
            random: lastCompile.baselines.random?.worst_exposure_pct,
            normal: lastCompile.baselines.normal?.worst_exposure_pct,
          }
        : { random: d?.baselines?.random, normal: d?.baselines?.normal };
    if (d?.worst_exposure_pct == null || b.random == null || b.normal == null) return null;
    return [
      { name: "Ours", value: d.worst_exposure_pct, fill: OURS },
      { name: "Random", value: b.random, fill: BASELINES[0] },
      { name: "Newest first", value: b.normal, fill: BASELINES[1] },
    ];
  }, [d, lastCompile]);

  const approvals = d?.approvals ?? [];
  const yes = approvals.filter((a) => a.decision === "approve").length;
  const mine = approvals.find((a) => a.approver_code === user?.code);
  const compileError = compile.error instanceof ApiError ? compile.error : null;

  const runCompile = () =>
    compile.mutate(
      { cap_pct: cap, new_min_pct: newShare, time_limit_s: 10 },
      {
        onSuccess: (out) => {
          setLastCompile(out);
          setSelected(out.paper.id);
        },
      },
    );

  return (
    <>
      <BentoGrid template="hub">
        <Tile area="title" label="Worst insider exposure">
          <TileLabel>Risk Compiler</TileLabel>
          <h1 className="display text-[1.6rem] md:text-display-md">Who could leak this paper?</h1>
          <p className="mt-2 max-w-prose text-umber">
            The paper is chosen so that the most any one insider has seen stays as small as it can
            be.
          </p>
          <div className="mt-5">
            {paper.isLoading || papers.isLoading ? (
              <LoadingTile className="h-20" />
            ) : d ? (
              <StatTile
                label="Worst insider exposure"
                value={pct(d.worst_exposure_pct ?? 0, 1)}
                sub={
                  d.worst_user_code
                    ? `Highest share: ${d.worst_user_code}. Cap ${liveCap}% of marks.`
                    : `No insider has seen any of it. Cap ${liveCap}%.`
                }
              />
            ) : (
              <EmptyState title="No paper compiled yet" />
            )}
          </div>
          {list.length > 0 && (
            <div className="mt-5 flex flex-wrap gap-2" role="tablist" aria-label="Paper versions">
              {list.slice(0, 6).map((p) => (
                <button
                  key={p.id}
                  role="tab"
                  aria-selected={p.id === current}
                  onClick={() => setSelected(p.id)}
                  className={cn(
                    "inline-flex min-h-11 items-center gap-2 rounded-full border px-3 text-sm transition-colors md:min-h-9",
                    p.id === current
                      ? "border-ink bg-ink text-paper"
                      : "border-ink/20 bg-paper-50 hover:border-ink/50",
                  )}
                >
                  <span className="font-mono">v{p.version}</span>
                  <StatusMark
                    tone={paperTone[p.status] ?? "neutral"}
                    className={p.id === current ? "text-paper" : ""}
                  />
                  <span>{p.status_label.split(":")[0]}</span>
                </button>
              ))}
            </div>
          )}
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Insider towers">
          <Scene3D
            scene="towers"
            props={{ towers, cap: liveCap, phase: `${d?.id}:${view}` }}
            label={`One tower per insider: ${view === "worst" ? "worst case before the paper" : "share of this paper"}`}
            fallback={<TowersFallback heights={towers.map((t) => t.pct)} />}
          />
          <div className="absolute left-4 top-4 flex flex-col gap-1">
            <span className="text-micro uppercase tracking-[0.12em] text-umber">
              One tower per insider
            </span>
            <div className="flex gap-1" role="group" aria-label="Tower height">
              {(["worst", "paper"] as const).map((v) => (
                <button
                  key={v}
                  onClick={() => setView(v)}
                  aria-pressed={view === v}
                  className={cn(
                    "min-h-9 rounded-full border px-3 text-xs",
                    view === v ? "border-ink bg-ink text-paper" : "border-ink/20 bg-paper-50/90",
                  )}
                >
                  {v === "worst" ? "Worst case before compiling" : "Share of this paper"}
                </button>
              ))}
            </div>
          </div>
          <ol
            className="absolute bottom-3 left-3 right-3 flex flex-wrap gap-1.5"
            aria-label="Insider shares"
          >
            {towers.map((t) => (
              <li
                key={t.code}
                className={cn(
                  "rounded-full bg-paper-50/90 px-2 py-0.5 font-mono text-[11px] tabular-nums",
                  t.focus ? "ring-1 ring-ink" : "",
                )}
                title={`${ROLE_LABELS[t.role]} ${t.code}: worst case ${t.worst}%, this paper ${t.paperPct}%`}
              >
                {t.code} {view === "worst" ? t.worst : t.paperPct}%
              </li>
            ))}
            <li className="rounded-full bg-steel px-2 py-0.5 text-[11px] text-ink">
              Plane = {liveCap}% cap
            </li>
          </ol>
        </Tile>

        <Tile area="card" label="Approvals">
          <TileLabel>Approvals</TileLabel>
          {d ? (
            <>
              <div className="flex items-center gap-3">
                <span className="text-3xl font-medium tabular-nums">
                  {d.status === "signed" ? 2 : yes}
                </span>
                <span className="text-umber">of {d.approvals_needed} officials</span>
                <StatusChip tone={paperTone[d.status] ?? "neutral"} label={d.status_label} />
              </div>
              <ul className="mt-3 flex flex-col gap-1.5 text-sm">
                {approvals.length === 0 && <li className="text-umber">No decisions yet.</li>}
                {approvals.map((a) => (
                  <motion.li
                    key={a.approver_code}
                    initial={{ opacity: 0, x: -6 }}
                    animate={{ opacity: 1, x: 0 }}
                    className="flex items-center gap-2"
                  >
                    <StatusMark tone={a.decision === "approve" ? "ok" : "amber"} />
                    <span className="font-mono">{a.approver_code}</span>
                    <span>{a.decision === "approve" ? "approved" : "rejected"}</span>
                    <span className="ml-auto text-xs text-umber">{formatIST(a.at)}</span>
                  </motion.li>
                ))}
              </ul>
              {d.status === "signed" && (isAdmin || user?.role === "official") && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {isAdmin && (
                    <Button
                      variant="secondary"
                      size="sm"
                      loading={booklets.isPending}
                      onClick={() => booklets.mutate(d.id)}
                    >
                      Print 900 booklets
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      openPdf(`/booklets/sample/${d.id}.pdf`).catch(() =>
                        setPdfError("No booklets printed for this version yet."),
                      )
                    }
                  >
                    Sample booklets (PDF)
                  </Button>
                </div>
              )}
              {booklets.data && (
                <p className="mt-1 text-xs text-umber">
                  {booklets.data.count} booklets in sets {booklets.data.sets.join(", ")}.
                </p>
              )}
              {pdfError && <p className="mt-1 text-xs text-umber">{pdfError}</p>}
              {d.signed_hash && (
                <p className="mt-3 break-all font-mono text-[11px] text-umber">
                  Signed hash {d.signed_hash.slice(0, 24)}…
                </p>
              )}
            </>
          ) : (
            <LoadingTile className="h-24" />
          )}
        </Tile>

        <Tile area="text" label="Blueprint check">
          <TileLabel>Blueprint check</TileLabel>
          {check.length ? (
            <ul className="flex flex-col gap-1.5 text-sm">
              {check.map((c) => (
                <li key={c.rule} className="flex items-baseline gap-2">
                  <StatusMark tone={c.ok ? "ok" : "red"} />
                  <span className="font-medium">{c.rule}</span>
                  <span className="ml-auto text-right text-umber">{c.value}</span>
                  <span className="sr-only">{c.ok ? "passes" : "fails"}</span>
                </li>
              ))}
            </ul>
          ) : (
            <LoadingTile className="h-32" />
          )}
        </Tile>

        <Tile area="media" label="Exposure comparison">
          <TileLabel>Worst insider exposure, three ways</TileLabel>
          {chart ? (
            <>
              <div className="h-40">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={chart}
                    layout="vertical"
                    margin={{ left: 8, right: 36, top: 4, bottom: 4 }}
                  >
                    <CartesianGrid {...chartTheme.grid} horizontal={false} />
                    <XAxis type="number" domain={[0, 25]} unit="%" {...chartTheme.axis} />
                    <YAxis type="category" dataKey="name" width={84} {...chartTheme.axis} />
                    <ReferenceLine
                      x={liveCap}
                      stroke="#73A1B2"
                      strokeDasharray="4 3"
                      label={{ value: "cap", fill: "#57473A", fontSize: 11, position: "top" }}
                    />
                    <Bar dataKey="value" radius={[0, 6, 6, 0]} isAnimationActive>
                      {chart.map((c) => (
                        <Cell key={c.name} fill={c.fill} />
                      ))}
                      <LabelList
                        dataKey="value"
                        position="right"
                        formatter={(v: number) => `${v}%`}
                        fill="#290907"
                        fontSize={12}
                      />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-1 text-xs text-umber">
                Ours {pct(chart[0]!.value, 1)} against {pct(chart[1]!.value, 1)} for random papers
                meeting the same blueprint and {pct(chart[2]!.value, 1)} when the newest questions
                are taken first.
              </p>
            </>
          ) : (
            <EmptyState title="Compile to compare" />
          )}
        </Tile>

        <Tile area="body" variant="plain" className="!p-0" label="Last compile">
          {lastCompile && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="rounded-tile border border-ink/10 bg-paper-50 p-4 text-sm"
            >
              <span className="font-medium">v{lastCompile.paper.version}</span> solved in{" "}
              <span className="tabular-nums">{lastCompile.solve_ms} ms</span> (
              {lastCompile.solver_status}).{" "}
              {lastCompile.per_user.filter((u) => u.exposure_pct > 0).length} insiders know any of
              it.
            </motion.div>
          )}
        </Tile>

        <Tile area="cta" variant="dark" stickyMobile label="Actions">
          {isAdmin && (
            <div className="flex flex-col gap-3">
              <div className="grid grid-cols-2 gap-3 max-md:hidden">
                <label className="text-xs text-paper/80">
                  Cap {cap}%
                  <input
                    type="range"
                    min={8}
                    max={30}
                    value={cap}
                    onChange={(e) => setCap(+e.target.value)}
                    className="mt-1 w-full accent-[#6E8658]"
                  />
                </label>
                <label className="text-xs text-paper/80">
                  Written this cycle ≥ {newShare}%
                  <input
                    type="range"
                    min={0}
                    max={60}
                    step={5}
                    value={newShare}
                    onChange={(e) => setNewShare(+e.target.value)}
                    className="mt-1 w-full accent-[#6E8658]"
                  />
                </label>
              </div>
              <Button
                variant="secondary"
                size="lg"
                full
                loading={compile.isPending}
                onClick={runCompile}
              >
                Compile paper
              </Button>
              {compileError && <p className="text-sm text-paper">{compileError.message}</p>}
            </div>
          )}
          {isOfficial && d && (
            <div className="flex flex-col gap-2">
              {d.status !== "draft" ? (
                <p className="text-sm text-paper/90">
                  v{d.version} is {d.status}. Only drafts take approvals.
                </p>
              ) : mine ? (
                <p className="text-sm text-paper/90">
                  You recorded a decision on v{d.version}. A second official must approve.
                </p>
              ) : (
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="lg"
                    full
                    loading={approve.isPending}
                    onClick={() => approve.mutate({ id: d.id, decision: "approve" })}
                  >
                    Approve v{d.version}
                  </Button>
                  <Button
                    variant="ghost"
                    size="lg"
                    className="text-paper hover:bg-paper/10"
                    onClick={() => approve.mutate({ id: d.id, decision: "reject" })}
                  >
                    Reject
                  </Button>
                </div>
              )}
              {approve.error && (
                <p className="text-sm text-paper">{(approve.error as Error).message}</p>
              )}
            </div>
          )}
        </Tile>
      </BentoGrid>

      <WorkArea title="Chosen questions">
        {paper.error ? (
          <ErrorState error={paper.error} onRetry={() => paper.refetch()} />
        ) : d ? (
          <DataTable
            columns={qColumns}
            rows={d.questions}
            rowKey={(q) => q.question_id}
            caption={`Questions on paper v${d.version}`}
          />
        ) : (
          <LoadingTile className="h-40" />
        )}
      </WorkArea>
    </>
  );
}
