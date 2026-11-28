/**
 * Question Workspace (guide modules 1 and 3). Owner: P2. Template: ledger.
 * Insiders read their own copy (their versions, their option order, decoys mixed in)
 * under a visible overlay; every open is logged with its dwell time. HQ sees two
 * insiders' copies side by side: the same questions, different DNA.
 * Data: POST /sessions/start, GET /workspace, POST /access, GET /copies/compare.
 */
import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "@/auth/AuthProvider";
import { useRecordAccess, useStartSession, useWorkspace, type Workspace } from "@/api/exposure";
import { useCompare, useRegenerateCodebook, useSignoffCounts } from "@/api/dna";
import { SignoffQueue } from "./Signoff";
import { openPdf } from "@/api/files";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { StatTile } from "@/components/StatTile";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { cn } from "@/lib/cn";
import { formatIST } from "@/lib/format";
import { ROLE_LABELS } from "@/lib/status";
import { sup } from "@/lib/sup";

const LETTERS = "ABCD";

/** The faint diagonal overlay that names the holder (a deterrent, guide module 3). */
function Overlay({ text }: { text: string }) {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden">
      <div className="absolute -inset-1/2 flex rotate-[-24deg] flex-col justify-center gap-10 opacity-[0.11]">
        {Array.from({ length: 14 }, (_, r) => (
          <div
            key={r}
            className="whitespace-nowrap font-mono text-sm text-umber"
            style={{ marginLeft: (r % 2) * -120 }}
          >
            {Array.from({ length: 4 }, () => text).join("     ")}
          </div>
        ))}
      </div>
    </div>
  );
}

function sessionKey(code: string) {
  return `pt.ws.${code}`;
}

function InsiderWorkspace() {
  const { user } = useAuth();
  const start = useStartSession();
  const record = useRecordAccess();
  const [sessionId, setSessionId] = useState<string | null>(() => {
    try {
      return user ? window.sessionStorage.getItem(sessionKey(user.code)) : null;
    } catch {
      return null;
    }
  });
  const ws = useWorkspace(sessionId);
  const [current, setCurrent] = useState(0);
  const openedAt = useRef<number>(Date.now());
  const [logged, setLogged] = useState(0);

  useEffect(() => {
    if (sessionId || !user || start.isPending) return;
    start.mutate(
      { device_label: `${user.code.toLowerCase()}-desk` },
      {
        onSuccess: (s) => {
          setSessionId(s.session_id);
          try {
            window.sessionStorage.setItem(sessionKey(user.code), s.session_id);
          } catch {
            /* ignore */
          }
        },
      },
    );
  }, [sessionId, user]); // eslint-disable-line react-hooks/exhaustive-deps

  // a stale session (after a reset) 404s: start a new one
  useEffect(() => {
    if (ws.error && user) {
      try {
        window.sessionStorage.removeItem(sessionKey(user.code));
      } catch {
        /* ignore */
      }
      setSessionId(null);
    }
  }, [ws.error, user]);

  const data: Workspace | undefined = ws.data;
  const qs = data?.questions ?? [];
  const q = qs[current];

  const go = (next: number) => {
    if (!data || !q || next === current) return;
    const dwell = Date.now() - openedAt.current;
    record.mutate(
      {
        session_id: data.session_id,
        question_id: q.question_id,
        action: user?.role === "translator" ? "translate" : "view",
        dwell_ms: dwell,
      },
      { onSuccess: () => setLogged((n) => n + 1) },
    );
    openedAt.current = Date.now();
    setCurrent(Math.max(0, Math.min(qs.length - 1, next)));
  };

  const out = (data?.rough_sheets ?? []).filter((r) => r.status === "out");

  return (
    <>
      <BentoGrid template="ledger">
        <Tile area="title" label="Your block">
          <TileLabel>Question workspace</TileLabel>
          <h1 className="display text-[1.5rem] md:text-display-md">
            {user ? `${ROLE_LABELS[user.role]} ${user.code}` : "Workspace"}
          </h1>
          {data ? (
            <>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <StatusChip tone={data.window_open ? "ok" : "neutral"} label={data.window_label} />
                {data.assignments.map((a) => (
                  <span
                    key={a.id}
                    className="rounded-full border border-ink/15 px-2 py-0.5 font-mono text-xs"
                  >
                    {a.block_id}
                  </span>
                ))}
              </div>
              <div className="mt-5 grid grid-cols-2 gap-4">
                <StatTile size="md" label="Items in your copy" value={qs.length} />
                <StatTile
                  size="md"
                  label="Opens logged now"
                  value={logged}
                  sub={`session ${data.session_ref}`}
                />
              </div>
            </>
          ) : ws.error ? (
            <ErrorState error={ws.error} />
          ) : (
            <LoadingTile className="mt-4 h-24" />
          )}
        </Tile>

        <Tile area="hero" bleed label="Reader">
          {data && <Overlay text={data.overlay_text} />}
          {q ? (
            <AnimatePresence mode="wait">
              <motion.article
                key={q.question_id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25 }}
                className="relative flex h-full flex-col p-5 md:p-7"
              >
                <div className="flex items-center gap-2 text-micro uppercase tracking-[0.12em] text-umber">
                  <span>{q.code}</span>
                  <span>·</span>
                  <span>{q.block_id}</span>
                  <span>·</span>
                  <span className="normal-case tracking-normal">{q.topic}</span>
                </div>
                <p className="mt-4 max-w-prose text-lg leading-relaxed md:text-xl">{sup(q.text)}</p>
                <ol className="mt-5 grid gap-2 sm:grid-cols-2">
                  {q.options.map((o, i) => (
                    <li
                      key={i}
                      className="flex items-center gap-3 rounded-xl border border-ink/10 bg-paper-50/80 px-3 py-2"
                    >
                      <span className="font-mono text-sm text-umber">{LETTERS[i]}</span>
                      <span>{sup(o)}</span>
                    </li>
                  ))}
                </ol>
                {q.text_hi && (
                  <div lang="hi" className="mt-5 rounded-xl border border-ink/10 bg-mist/40 p-4">
                    <div className="text-micro uppercase tracking-[0.12em] text-umber">
                      Your Hindi version
                    </div>
                    <p className="mt-2 max-w-prose text-lg leading-relaxed">{sup(q.text_hi)}</p>
                    <ol className="mt-3 grid gap-1.5 sm:grid-cols-2">
                      {(q.options_hi ?? []).map((o, i) => (
                        <li key={i} className="flex items-center gap-3 text-sm">
                          <span className="font-mono text-umber">{LETTERS[i]}</span>
                          <span>{sup(o)}</span>
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
                <div className="mt-auto flex items-center gap-2 pt-5">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={current === 0}
                    onClick={() => go(current - 1)}
                  >
                    Previous
                  </Button>
                  <Button
                    size="sm"
                    disabled={current >= qs.length - 1}
                    onClick={() => go(current + 1)}
                  >
                    Next item
                  </Button>
                  <span className="ml-auto text-xs tabular-nums text-umber">
                    {current + 1} / {qs.length}
                  </span>
                </div>
              </motion.article>
            </AnimatePresence>
          ) : (
            <div className="relative p-6">
              <EmptyState title={data ? "Nothing to show" : "Opening your copy"}>
                {data?.window_label}
              </EmptyState>
            </div>
          )}
        </Tile>

        <Tile area="card" label="Rough sheets">
          <TileLabel>Rough sheets</TileLabel>
          {data ? (
            data.rough_sheets.length ? (
              <>
                <p className="mb-2 text-sm">
                  {data.rough_sheets.length - out.length} of {data.rough_sheets.length} returned
                </p>
                <ul className="flex flex-col gap-1 text-sm">
                  {data.rough_sheets.slice(-6).map((r) => (
                    <li key={r.serial} className="flex items-center gap-2">
                      <StatusMark tone={r.status === "out" ? "amber" : "ok"} />
                      <span className="font-mono text-xs">{r.serial}</span>
                      <span className="ml-auto text-xs text-umber">{r.status_label}</span>
                    </li>
                  ))}
                </ul>
                {out.length > 0 && (
                  <p className="mt-2 text-xs text-umber">
                    Return every sheet before you leave the room; the count is checked.
                  </p>
                )}
              </>
            ) : (
              <EmptyState title="No sheets issued" />
            )
          ) : (
            <LoadingTile className="h-24" />
          )}
        </Tile>

        <Tile area="text" label="About this copy">
          <TileLabel>This copy is yours</TileLabel>
          <p className="text-sm">
            Every insider&apos;s copy is worded and ordered a little differently, and the overlay
            names you and this session. Each item you open is logged with how long it stayed open.
          </p>
          {data && (
            <p className="mt-3 break-words font-mono text-[11px] text-umber">{data.overlay_text}</p>
          )}
        </Tile>

        <Tile area="cta" variant="dark" stickyMobile label="Actions">
          <p className="text-sm text-paper/85">
            Downloads, copying and printing are switched off here.
          </p>
          <Button
            variant="secondary"
            size="lg"
            full
            className="mt-3"
            disabled={!q || current >= qs.length - 1}
            onClick={() => go(current + 1)}
          >
            Next item
          </Button>
        </Tile>
      </BentoGrid>

      <WorkArea title="Items">
        {qs.length ? (
          <ol className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 xl:grid-cols-4">
            {qs.map((it, i) => (
              <li key={it.question_id}>
                <button
                  onClick={() => go(i)}
                  className={cn(
                    "flex min-h-11 w-full items-center gap-2 rounded-lg border px-3 text-left text-sm transition-colors",
                    i === current
                      ? "border-ink bg-ink text-paper"
                      : "border-ink/10 hover:border-ink/40",
                  )}
                >
                  <span className="font-mono text-xs">{it.code}</span>
                  <span className={cn("truncate", i === current ? "text-paper/80" : "text-umber")}>
                    {it.topic}
                  </span>
                </button>
              </li>
            ))}
          </ol>
        ) : (
          <EmptyState
            title={data?.window_open === false ? "Locked outside your window" : "No items"}
          />
        )}
      </WorkArea>
      {user?.role === "setter" && <SignoffQueue />}
    </>
  );
}

function SignoffSummary() {
  const counts = useSignoffCounts();
  const regen = useRegenerateCodebook();
  const c = counts.data;
  return (
    <WorkArea
      title="Expert sign-off"
      actions={
        <Button
          variant="secondary"
          size="sm"
          loading={regen.isPending}
          onClick={() => regen.mutate()}
        >
          Rebuild codebook from signed-off versions
        </Button>
      }
    >
      {c ? (
        <p className="text-sm">
          {c.signed_off} of {c.variant_questions} questions have their versions signed off by the
          setter who wrote them; {c.pending} are waiting and count as a single version until then.
          {regen.data &&
            ` Codebook rebuilt: ${regen.data.positions} positions, closest two insiders ${regen.data.min_distance_achieved} apart.`}
        </p>
      ) : (
        <LoadingTile className="h-10" />
      )}
    </WorkArea>
  );
}

// a setter and the translator of one of the setter's blocks: same questions, different DNA
const PAIRS: [string, string][] = [
  ["S-07", "T-07"],
  ["S-01", "T-01"],
  ["S-04", "T-02"],
  ["S-06", "T-05"],
];

function CopyCompare() {
  const [pair, setPair] = useState<[string, string]>(PAIRS[0]!);
  const cmp = useCompare(pair[0], pair[1]);
  const d = cmp.data;
  const [i, setI] = useState(0);
  const p = d?.pairs[Math.min(i, (d?.pairs.length ?? 1) - 1)];

  return (
    <>
      <BentoGrid template="ledger">
        <Tile area="title" label="Insider copies">
          <TileLabel>PaperDNA</TileLabel>
          <h1 className="display text-[1.5rem] md:text-display-md">
            Same questions, different DNA
          </h1>
          <p className="mt-2 text-umber">
            Two insiders who share a block read the same questions. Their versions and option order
            differ, so a leaked copy points back to its holder.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {PAIRS.map(([a, b]) => (
              <button
                key={a + b}
                onClick={() => {
                  setPair([a, b]);
                  setI(0);
                }}
                aria-pressed={pair[0] === a && pair[1] === b}
                className={cn(
                  "min-h-11 rounded-full border px-3 font-mono text-sm md:min-h-9",
                  pair[0] === a && pair[1] === b
                    ? "border-ink bg-ink text-paper"
                    : "border-ink/20 bg-paper-50",
                )}
              >
                {a} · {b}
              </button>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {pair.map((c) => (
              <Button
                key={c}
                variant="secondary"
                size="sm"
                onClick={() => openPdf(`/copies/${c}.pdf`)}
              >
                {c}&apos;s copy (PDF)
              </Button>
            ))}
          </div>
          {d && (
            <div className="mt-5 grid grid-cols-2 gap-4">
              <StatTile size="md" label="Shared items" value={d.shared} />
              <StatTile
                size="md"
                label="Differ"
                value={d.differing_positions}
                sub="version or option order"
              />
            </div>
          )}
        </Tile>

        <Tile area="hero" bleed variant="mist" label="Side by side">
          {cmp.isLoading ? (
            <LoadingTile className="absolute inset-4" />
          ) : !p ? (
            <div className="p-6">
              <EmptyState title="These two share no items" />
            </div>
          ) : (
            <div className="grid h-full grid-cols-1 gap-3 p-4 md:grid-cols-2 md:p-5">
              {[
                { who: pair[0], text: p.a_text, opts: p.a_options },
                { who: pair[1], text: p.b_text, opts: p.b_options },
              ].map((c, k) => (
                <motion.div
                  key={c.who + p.question_id}
                  initial={{ opacity: 0, rotateY: k ? -8 : 8 }}
                  animate={{ opacity: 1, rotateY: 0 }}
                  className="relative overflow-hidden rounded-xl border border-ink/10 bg-paper-50 p-4 shadow-tile"
                >
                  <Overlay text={`${c.who} · working copy`} />
                  <div className="relative">
                    <div className="mb-2 flex items-center justify-between font-mono text-xs text-umber">
                      <span>{c.who}</span>
                      <span>{p.code}</span>
                    </div>
                    <p className="text-[15px] leading-relaxed">{sup(c.text)}</p>
                    <ol className="mt-3 flex flex-col gap-1 text-sm">
                      {c.opts.map((o, j) => {
                        const other = k ? p.a_options : p.b_options;
                        const moved = other[j] !== o;
                        return (
                          <li
                            key={j}
                            className={cn("flex gap-2 rounded px-1", moved && "bg-steel/25")}
                          >
                            <span className="font-mono text-umber">{LETTERS[j]}</span>
                            {sup(o)}
                          </li>
                        );
                      })}
                    </ol>
                  </div>
                </motion.div>
              ))}
            </div>
          )}
        </Tile>

        <Tile area="card" label="What differs">
          <TileLabel>What differs here</TileLabel>
          {p ? (
            <ul className="flex flex-col gap-2 text-sm">
              <li className="flex items-center gap-2">
                <StatusMark tone={p.same_version ? "neutral" : "info"} />
                {p.same_version
                  ? "Same version of the question"
                  : "Different version (numbers differ)"}
              </li>
              <li className="flex items-center gap-2">
                <StatusMark tone={p.same_order ? "neutral" : "info"} />
                {p.same_order
                  ? "Same option order"
                  : "Different option order (moved options shaded)"}
              </li>
            </ul>
          ) : (
            <EmptyState title="Pick a pair" />
          )}
        </Tile>

        <Tile area="text" label="Why it matters">
          <TileLabel>Why it matters</TileLabel>
          <p className="text-sm">
            Each version a leak shows multiplies or divides the evidence for each holder. Decoys go
            further: two items per insider that will never be on a paper. One found outside points
            at a single person, as a lead that still needs a second piece of evidence.
          </p>
        </Tile>

        <Tile area="cta" variant="dark" label="Step through">
          <div className="flex items-center gap-2">
            <Button variant="secondary" disabled={!d || i === 0} onClick={() => setI(i - 1)}>
              Previous
            </Button>
            <Button
              variant="secondary"
              full
              disabled={!d || i >= (d?.pairs.length ?? 1) - 1}
              onClick={() => setI(i + 1)}
            >
              Next shared item
            </Button>
          </div>
          {d && (
            <p className="mt-2 text-center text-xs tabular-nums text-paper/70">
              {Math.min(i + 1, d.pairs.length)} of {d.pairs.length}
            </p>
          )}
        </Tile>
      </BentoGrid>
      <SignoffSummary />
      <WorkArea title="Every shared item">
        {d ? (
          <ol className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 xl:grid-cols-6">
            {d.pairs.map((x, k) => (
              <li key={x.question_id}>
                <button
                  onClick={() => setI(k)}
                  className={cn(
                    "flex min-h-11 w-full items-center gap-2 rounded-lg border px-2 text-sm",
                    k === i ? "border-ink bg-ink text-paper" : "border-ink/10 hover:border-ink/40",
                  )}
                >
                  <span className="font-mono text-xs">{x.code}</span>
                  <span className="ml-auto text-[11px]">
                    {x.same_version && x.same_order ? "same" : "differs"}
                  </span>
                </button>
              </li>
            ))}
          </ol>
        ) : (
          <LoadingTile className="h-20" />
        )}
        <p className="mt-3 text-xs text-umber">
          Generated {formatIST(new Date().toISOString())} from the current codebook.
        </p>
      </WorkArea>
    </>
  );
}

export default function QuestionWorkspacePage() {
  const { user } = useAuth();
  return user?.role === "admin" ? <CopyCompare /> : <InsiderWorkspace />;
}
