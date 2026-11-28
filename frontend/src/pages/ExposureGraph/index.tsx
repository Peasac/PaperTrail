/**
 * Exposure Graph (guide module 1). Owner: P2. Template: atlas.
 * Person -> question -> session -> device -> room, the assignment rules (with the
 * refusal shown in words) and the behaviour scores that feed the attribution prior.
 * Data: GET /exposure/graph, /exposure/matrix, /exposure/projections, /blocks,
 * /assignments, /assignments/projection, /behaviour/scores; POST /assignments.
 */
import { Suspense, lazy, useMemo, useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "@/auth/AuthProvider";
import { apiFetch, ApiError, type Schemas } from "@/api/client";
import { usePapers } from "@/api/compiler";
import {
  useAssignments,
  useBehaviour,
  useBlocks,
  useCreateAssignment,
  useGraph,
  useMatrix,
  useProjection,
  type Assignment,
  type BehaviourScore,
} from "@/api/exposure";
import { useHealth } from "@/api/platform";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { DataTable, type Column } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { StatTile } from "@/components/StatTile";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { cn } from "@/lib/cn";
import { formatDateIST, pct } from "@/lib/format";
import { ROLE_LABELS, type Tone } from "@/lib/status";

const Graph = lazy(() => import("./Graph"));
const STAGE: Record<string, "set" | "moderate" | "translate" | "print"> = {
  setter: "set",
  moderator: "moderate",
  translator: "translate",
  printer: "print",
};
const assignTone: Record<string, Tone> = { active: "ok", ended: "neutral", blocked: "amber" };
const RULE_TITLE: Record<string, string> = {
  exposure_cap: "Refused: exposure cap",
  role_separation: "Refused: role separation",
  window_overlap: "Refused: time windows overlap",
};

function useProjections() {
  return useQuery({
    queryKey: ["exposure", "projections"],
    queryFn: () => apiFetch<Schemas["InsiderProjection"][]>("/exposure/projections"),
  });
}

function toLocalInput(d: Date) {
  const off = d.getTimezoneOffset();
  return new Date(d.getTime() - off * 60000).toISOString().slice(0, 16);
}

function Meter({ value, cap, label }: { value: number; cap: number; label: string }) {
  const max = Math.max(cap * 1.6, value + 2);
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs text-umber">
        <span>{label}</span>
        <span className="tabular-nums">{pct(value, 1)}</span>
      </div>
      <div className="relative h-3 overflow-hidden rounded-full bg-mist" aria-hidden>
        <motion.div
          className={cn("h-full rounded-full", value > cap ? "bg-ink" : "bg-moss")}
          initial={false}
          animate={{ width: `${(value / max) * 100}%` }}
          transition={{ type: "spring", stiffness: 120, damping: 18 }}
        />
        <div
          className="absolute inset-y-0 w-0.5 bg-steel"
          style={{ left: `${(cap / max) * 100}%` }}
        />
      </div>
    </div>
  );
}

const behaviourColumns: Column<BehaviourScore>[] = [
  {
    key: "who",
    header: "Insider",
    render: (b) => <span className="font-mono">{b.user_code}</span>,
  },
  { key: "role", header: "Role", render: (b) => ROLE_LABELS[b.role] ?? b.role, hideOnPhone: true },
  {
    key: "score",
    header: "Unusual behaviour",
    render: (b) => (
      <span className="flex items-center gap-2">
        <span className="h-2 w-24 overflow-hidden rounded-full bg-mist" aria-hidden>
          <span className="block h-full bg-umber" style={{ width: `${b.score_0_1 * 100}%` }} />
        </span>
        <span className="tabular-nums">{b.score_0_1.toFixed(2)}</span>
      </span>
    ),
  },
  {
    key: "dwell",
    header: "Dwell vs peers",
    render: (b) => `${b.features.dwell_ratio.toFixed(1)}×`,
  },
  {
    key: "off",
    header: "Off-hours",
    render: (b) => pct(b.features.off_hours_share * 100),
    hideOnPhone: true,
  },
  { key: "dev", header: "New devices", render: (b) => b.features.new_devices, hideOnPhone: true },
  { key: "oos", header: "Out of scope", render: (b) => b.features.out_of_scope },
  { key: "exp", header: "Export tries", render: (b) => b.features.export_attempts },
];

const assignColumns: Column<Assignment>[] = [
  {
    key: "who",
    header: "Insider",
    render: (a) => <span className="font-mono">{a.user_code}</span>,
  },
  { key: "block", header: "Block", render: (a) => <span className="font-mono">{a.block_id}</span> },
  { key: "stage", header: "Stage", render: (a) => a.stage },
  {
    key: "window",
    header: "Window",
    render: (a) => `${formatDateIST(a.window_start)} – ${formatDateIST(a.window_end)}`,
    hideOnPhone: true,
  },
  {
    key: "status",
    header: "Status",
    render: (a) => <StatusChip tone={assignTone[a.status] ?? "neutral"} label={a.status_label} />,
  },
];

export default function ExposureGraphPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [selected, setSelected] = useState<string | null>(null);
  const [showSessions, setShowSessions] = useState(false);
  const graph = useGraph();
  const papers = usePapers();
  const signed = (papers.data ?? []).find((p) => p.status === "signed");
  const matrix = useMatrix(signed?.id);
  const projections = useProjections();
  const behaviour = useBehaviour();
  const assignments = useAssignments();
  const blocks = useBlocks();
  const cap = useHealth().data?.exposure_cap_pct ?? 35;

  const onPaper = useMemo(() => new Set(signed?.question_ids ?? []), [signed]);
  const insiders = projections.data ?? [];
  const sel = insiders.find((i) => i.user_code === selected) ?? null;
  const seen = selected ? (matrix.data?.seen[selected] ?? []) : [];
  const seenOnPaper = seen.filter((q) => onPaper.has(q));
  const qLabel = useMemo(
    () =>
      new Map(
        (graph.data?.nodes ?? [])
          .filter((n) => n.type === "question")
          .map((n) => [n.id.slice(2), n.label]),
      ),
    [graph.data],
  );
  const score = behaviour.data?.find((b) => b.user_code === selected);

  // assignment form
  const [form, setForm] = useState({ user_code: "T-07", block_id: "PHY-B01" });
  const start = useMemo(() => new Date(), []);
  const [win, setWin] = useState({
    start: toLocalInput(start),
    end: toLocalInput(new Date(start.getTime() + 2 * 86400000)),
  });
  const target = insiders.find((i) => i.user_code === form.user_code);
  const blockList = (blocks.data ?? []).filter(
    (b) => !target?.subject || b.subject === target.subject,
  );
  const proj = useProjection(form.user_code, form.block_id || null);
  const create = useCreateAssignment();
  const refusal =
    create.error instanceof ApiError && create.error.status === 409
      ? (create.error.detail as { rule: string; message: string })
      : null;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!target) return;
    const b = blocks.data?.find((x) => x.block_id === form.block_id);
    create.mutate({
      user_code: form.user_code,
      stage: STAGE[target.role] ?? "translate",
      subject: b?.subject ?? target.subject ?? "Physics",
      block_id: form.block_id,
      window_start: new Date(win.start).toISOString(),
      window_end: new Date(win.end).toISOString(),
    });
  };

  return (
    <>
      <BentoGrid template="atlas">
        <Tile area="title" label="Exposure Graph">
          <TileLabel>Exposure Graph</TileLabel>
          <h1 className="display text-[1.5rem] md:text-display-md">Who has seen what</h1>
          <p className="mt-2 text-sm text-umber">
            Tap a person to light up every question, session, device and room they touched.
          </p>
          {sel ? (
            <div className="mt-4 grid grid-cols-2 gap-3">
              <StatTile
                size="md"
                label={`${sel.user_code} has seen`}
                value={seen.length}
                unit="items"
              />
              <StatTile
                size="md"
                label="Worst case"
                value={pct(sel.projected_pct, 1)}
                sub={`cap ${cap}% · ${sel.blocks.join(", ") || "no blocks"}`}
              />
            </div>
          ) : (
            <p className="mt-4 text-sm">
              {insiders.length} insiders ·{" "}
              {(graph.data?.nodes ?? []).filter((n) => n.type === "question").length} questions seen
              by someone
            </p>
          )}
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Exposure graph">
          {graph.error ? (
            <div className="p-6">
              <ErrorState error={graph.error} onRetry={() => graph.refetch()} />
            </div>
          ) : graph.data ? (
            <Suspense
              fallback={<LoadingTile className="absolute inset-4" label="Drawing the graph" />}
            >
              <Graph
                data={graph.data}
                selected={selected}
                onSelect={setSelected}
                onPaper={onPaper}
                showSessions={showSessions}
              />
            </Suspense>
          ) : (
            <LoadingTile className="absolute inset-4" label="Loading the graph" />
          )}
          <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
            {insiders.map((i) => (
              <button
                key={i.user_code}
                onClick={() => setSelected(selected === i.user_code ? null : i.user_code)}
                aria-pressed={selected === i.user_code}
                className={cn(
                  "min-h-9 rounded-full border px-2.5 font-mono text-xs transition-colors",
                  selected === i.user_code
                    ? "border-ink bg-ink text-paper"
                    : "border-ink/15 bg-paper-50/90 hover:border-ink/50",
                )}
              >
                {i.user_code}
              </button>
            ))}
          </div>
          <label className="absolute bottom-3 right-3 flex min-h-9 items-center gap-2 rounded-full bg-paper-50/90 px-3 text-xs">
            <input
              type="checkbox"
              checked={showSessions}
              onChange={(e) => setShowSessions(e.target.checked)}
            />
            Sessions, devices and rooms
          </label>
        </Tile>

        <Tile area="card" label="At-risk questions">
          <TileLabel>At risk on the signed paper</TileLabel>
          {!selected ? (
            <EmptyState title="Pick a person">
              The questions they saw that sit on paper v{signed?.version ?? "–"} show here.
            </EmptyState>
          ) : (
            <AnimatePresence mode="wait">
              <motion.div
                key={selected}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
              >
                <div className="flex items-baseline gap-2">
                  <span className="text-3xl font-medium tabular-nums">{seenOnPaper.length}</span>
                  <span className="text-umber">
                    of 45 on the paper · {pct(matrix.data?.paper_share?.[selected] ?? 0, 1)} of
                    marks
                  </span>
                </div>
                <div className="mt-3 flex flex-wrap gap-1">
                  {seenOnPaper.length === 0 ? (
                    <StatusChip tone="ok" label="Knows nothing on this paper" />
                  ) : (
                    seenOnPaper.map((q) => (
                      <span
                        key={q}
                        className="rounded border border-ink px-1.5 py-0.5 font-mono text-[11px]"
                      >
                        {qLabel.get(q) ?? q.slice(0, 6)}
                      </span>
                    ))
                  )}
                </div>
                {score && (
                  <p className="mt-3 text-xs text-umber">
                    Behaviour score {score.score_0_1.toFixed(2)}: a weak prior for attribution,
                    never evidence on its own.
                  </p>
                )}
              </motion.div>
            </AnimatePresence>
          )}
        </Tile>

        <Tile area="text" label="Legend">
          <TileLabel>Legend</TileLabel>
          <ul className="grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
            <li className="flex items-center gap-2">
              <span className="size-3 rounded-full bg-ink" /> Person
            </li>
            <li className="flex items-center gap-2">
              <span className="size-2.5 border border-umber bg-mist" /> Question
            </li>
            <li className="flex items-center gap-2">
              <span className="size-2.5 border-2 border-ink bg-mist" /> On signed paper
            </li>
            <li className="flex items-center gap-2">
              <span className="size-2.5 rotate-45 bg-umber" /> Decoy
            </li>
            <li className="flex items-center gap-2">
              <span className="size-2 rounded-full bg-steel" /> Session
            </li>
            <li className="flex items-center gap-2">
              <span className="size-0 border-x-[6px] border-b-[10px] border-x-transparent border-b-umber" />{" "}
              Device
            </li>
            <li className="flex items-center gap-2">
              <span className="h-2.5 w-4 rounded bg-moss" /> Room
            </li>
          </ul>
        </Tile>

        <Tile area="cta" variant="dark" label="Actions">
          <div className="flex flex-col gap-2">
            <Button variant="secondary" full disabled={!selected} onClick={() => setSelected(null)}>
              Clear selection
            </Button>
            <a
              href="#assign"
              className="text-center text-sm text-paper/80 underline-offset-2 hover:underline"
            >
              Assign a block ↓
            </a>
          </div>
        </Tile>
      </BentoGrid>

      {isAdmin && (
        <WorkArea title="Assign a block" className="scroll-mt-20">
          <form
            id="assign"
            onSubmit={submit}
            className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_1fr]"
          >
            <div className="grid grid-cols-2 gap-3">
              <label className="text-sm">
                Insider
                <select
                  value={form.user_code}
                  onChange={(e) => {
                    const next = insiders.find((i) => i.user_code === e.target.value);
                    const first = (blocks.data ?? []).find((b) => b.subject === next?.subject);
                    setForm({
                      user_code: e.target.value,
                      block_id: first?.block_id ?? form.block_id,
                    });
                    create.reset();
                  }}
                  className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2"
                >
                  {insiders.map((i) => (
                    <option key={i.user_code} value={i.user_code}>
                      {i.user_code} · {ROLE_LABELS[i.role]}
                      {i.subject ? ` · ${i.subject}` : ""}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                Block
                <select
                  value={form.block_id}
                  onChange={(e) => {
                    setForm({ ...form, block_id: e.target.value });
                    create.reset();
                  }}
                  className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2"
                >
                  {blockList.map((b) => (
                    <option key={b.block_id} value={b.block_id}>
                      {b.block_id} · {b.families} families
                      {b.holders.length ? ` · ${b.holders.join(", ")}` : ""}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                Window opens
                <input
                  type="datetime-local"
                  value={win.start}
                  onChange={(e) => setWin({ ...win, start: e.target.value })}
                  className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2"
                />
              </label>
              <label className="text-sm">
                Window closes
                <input
                  type="datetime-local"
                  value={win.end}
                  onChange={(e) => setWin({ ...win, end: e.target.value })}
                  className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2"
                />
              </label>
              <p className="col-span-2 text-xs text-umber">
                Stage follows the role ({target ? STAGE[target.role] : "–"}). A person who set a
                question cannot moderate or translate it.
              </p>
            </div>
            <div className="flex flex-col gap-3">
              {proj.data && (
                <>
                  <Meter
                    label={`${form.user_code} today (worst case)`}
                    value={proj.data.current_pct}
                    cap={proj.data.cap_pct}
                  />
                  <Meter
                    label={`with ${form.block_id}`}
                    value={proj.data.projected_pct}
                    cap={proj.data.cap_pct}
                  />
                  <p className="text-xs text-umber">
                    Worst case: every family they have seen ends up on the paper. Blue line: the{" "}
                    {proj.data.cap_pct}% cap.
                  </p>
                </>
              )}
              <Button type="submit" loading={create.isPending} className="self-start">
                Assign {form.block_id} to {form.user_code}
              </Button>
              <AnimatePresence>
                {refusal && (
                  <motion.div
                    role="alert"
                    initial={{ opacity: 0, y: -4 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    className="rounded-xl bg-ink p-4 text-paper"
                  >
                    <div className="flex items-center gap-2 font-medium">
                      <StatusMark tone="red" className="text-paper" />{" "}
                      {RULE_TITLE[refusal.rule] ?? "Refused"}
                    </div>
                    <p className="mt-1 text-sm text-paper/90">{refusal.message}</p>
                    <p className="mt-1 text-xs text-paper/70">The refusal is kept on the ledger.</p>
                  </motion.div>
                )}
                {create.data && (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="rounded-xl border border-moss bg-moss/20 p-4 text-sm"
                  >
                    Assigned {create.data.assignment.block_id} to {create.data.assignment.user_code}
                    . Worst case now {pct(create.data.projected_exposure_pct, 1)}.
                  </motion.div>
                )}
                {create.error && !refusal && <ErrorState error={create.error} />}
              </AnimatePresence>
            </div>
          </form>
        </WorkArea>
      )}

      <WorkArea title="Behaviour signals">
        <p className="mb-3 max-w-prose text-sm text-umber">
          An isolation forest compares each person-day with the rest: dwell time against peers in
          the same role, off-hours work, new devices, attempts outside scope and export attempts. It
          only nudges the attribution prior (between ×0.5 and ×2).
        </p>
        {behaviour.data ? (
          <DataTable
            columns={behaviourColumns}
            rows={behaviour.data}
            rowKey={(b) => b.user_code}
            caption="Behaviour scores"
            onRowClick={(b) => setSelected(b.user_code)}
          />
        ) : (
          <LoadingTile className="h-32" />
        )}
      </WorkArea>

      <WorkArea title="Assignments">
        {assignments.data ? (
          <DataTable
            columns={assignColumns}
            rows={[...assignments.data].sort(
              (a, b) => (a.status === "blocked" ? -1 : 0) - (b.status === "blocked" ? -1 : 0),
            )}
            rowKey={(a) => a.id}
            caption="Assignments, refused ones first"
          />
        ) : (
          <LoadingTile className="h-32" />
        )}
      </WorkArea>
    </>
  );
}
