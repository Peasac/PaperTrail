/**
 * Forensic Lab (guide modules 5, 6, 8). Owner: P3. Template: hub.
 * Read a leak, match it to our paper, read which versions it shows, rank leads (never
 * a verdict on a person), follow a booklet to its envelope, send matched questions to
 * Phoenix and export the evidence pack.
 * Data: POST /leaks, GET /leaks, GET /leaks/{id} (polled while processing),
 * GET /leaks/{id}/attribution, POST /phoenix/quarantine, GET /evidence/{id}.pdf.
 */
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import type { Schemas } from "@/api/client";
import { useQuarantineItems } from "@/api/compiler";
import { useRequestReveal } from "@/api/privacy";
import { RevealList } from "@/components/Reveals";
import { useBlobUrl, openPdf } from "@/api/files";
import { EngineLine } from "@/components/EngineLine";
import { evidenceUrl, useAttribution, useLeak, useLeaks, useUploadLeak } from "@/api/radar";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { DataTable, type Column } from "@/components/DataTable";
import { NoticeBanner } from "@/components/NoticeBanner";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { HelixFallback } from "@/components/SceneFallbacks";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { cn } from "@/lib/cn";
import { formatIST } from "@/lib/format";
import { attributionTone, packetTone, verdictTone } from "@/lib/status";
import type { Bead } from "@/scenes/HelixScene";

type Match = Schemas["LeakMatchOut"];
const GUESS_MAX = 0.62;
const STEPS = [
  "Reading the file",
  "Splitting into questions",
  "Matching our bank",
  "Ranking leads",
];

const matchColumns: Column<Match>[] = [
  {
    key: "n",
    header: "Leak #",
    render: (m) => <span className="tabular-nums">{m.leak_q_index}</span>,
  },
  {
    key: "q",
    header: "Our question",
    render: (m) => (
      <span className="font-mono text-sm">{m.question_code ?? m.question_id.slice(0, 8)}</span>
    ),
  },
  {
    key: "text",
    header: "What the leak says",
    render: (m) => <span className="line-clamp-2 text-sm text-umber">{m.leak_text}</span>,
    hideOnPhone: true,
  },
  {
    key: "sim",
    header: "Similarity",
    render: (m) => <span className="tabular-nums">{m.similarity.toFixed(2)}</span>,
  },
  {
    key: "ver",
    header: "Version read",
    render: (m) => (
      <span className="flex flex-wrap items-center gap-1">
        {m.variant_index != null ? (
          <StatusChip tone="info" label={`version ${m.variant_index + 1}`} />
        ) : (
          <span className="text-xs text-umber">not readable</span>
        )}
        {m.lang === "hi" && <StatusChip tone="neutral" label="Hindi" />}
      </span>
    ),
  },
  {
    key: "opt",
    header: "Option order",
    render: (m) =>
      m.option_perm ? (
        <StatusChip tone="info" label="read" />
      ) : (
        <span className="text-xs text-umber">—</span>
      ),
  },
  {
    key: "guess",
    header: "Guessability",
    render: (m) => (
      <span className={cn("tabular-nums", m.guessability > GUESS_MAX && "font-medium")}>
        {m.guessability.toFixed(2)}
        {m.guessability > GUESS_MAX ? " generic" : ""}
      </span>
    ),
  },
  {
    key: "decoy",
    header: "Decoy",
    render: (m) => (m.is_decoy_hit ? <StatusChip tone="lead" label="Decoy hit" /> : ""),
  },
];

function times(log10: number) {
  if (Math.abs(log10) < 0.005) return "×1";
  const v = Math.pow(10, log10);
  if (v >= 1000) return `×10^${log10.toFixed(1)}`;
  if (v >= 1) return `×${v.toFixed(v >= 10 ? 0 : 1)}`;
  return `÷${(1 / v).toFixed(1)}`;
}

function Uploader({ onUploaded }: { onUploaded: (id: string) => void }) {
  const upload = useUploadLeak();
  const [text, setText] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const send = (file?: File | null) =>
    upload.mutate(
      { file: file ?? null, text: file ? undefined : text },
      { onSuccess: (o) => onUploaded(o.duplicate_of ?? o.leak_id) },
    );
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (text.trim()) send(null);
  };
  return (
    <form onSubmit={submit} className="flex flex-col gap-2">
      <input
        ref={fileRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,application/pdf"
        className="hidden"
        onChange={(e) => send(e.target.files?.[0])}
      />
      <Button
        type="button"
        variant="secondary"
        size="lg"
        full
        loading={upload.isPending}
        onClick={() => fileRef.current?.click()}
      >
        Upload a photo or PDF
      </Button>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="…or paste the leaked text"
        rows={2}
        className="w-full rounded-xl bg-paper-50 p-2 text-sm text-ink max-md:hidden"
      />
      {text.trim() && (
        <Button type="submit" variant="secondary" size="sm">
          Check pasted text
        </Button>
      )}
      {upload.error && <p className="text-sm text-paper">{(upload.error as Error).message}</p>}
    </form>
  );
}

export default function ForensicLabPage() {
  const [params, setParams] = useSearchParams();
  const leaks = useLeaks(true);
  const list = leaks.data ?? [];
  const selected =
    params.get("leak") ??
    list.find((l) => l.source !== "redteam")?.leak_id ??
    list[0]?.leak_id ??
    null;
  const leak = useLeak(selected);
  const L = leak.data;
  const done = L?.status === "done";
  const att = useAttribution(selected, done);
  const A = att.data;
  const quarantine = useQuarantineItems();
  const preview = useBlobUrl(L?.file_url);
  const [step, setStep] = useState(0);
  const [askFor, setAskFor] = useState<string | null>(null);
  const [why, setWhy] = useState("");
  const ask = useRequestReveal();

  useEffect(() => {
    if (L?.status !== "processing") return;
    const t = window.setInterval(() => setStep((s) => (s + 1) % STEPS.length), 700);
    return () => window.clearInterval(t);
  }, [L?.status]);

  const select = (id: string) => setParams({ leak: id });

  const beads = useMemo<Bead[]>(() => {
    if (!L) return [];
    const ms: Bead[] = L.matches.map((m) =>
      m.is_decoy_hit
        ? "decoy"
        : m.guessability > GUESS_MAX
          ? "generic"
          : m.variant_index != null || m.option_perm
            ? "version"
            : "match",
    );
    const unmatched = Math.max(0, (L.leak_questions ?? ms.length) - ms.length);
    return [...ms, ...Array<Bead>(Math.min(unmatched, 20)).fill("plain")];
  }, [L]);

  const counts = useMemo(() => {
    const m = L?.matches ?? [];
    return {
      total: m.length,
      generic: m.filter((x) => x.guessability > GUESS_MAX && !x.is_decoy_hit).length,
      version: m.filter((x) => x.variant_index != null || x.option_perm).length,
      decoy: m.filter((x) => x.is_decoy_hit).length,
    };
  }, [L]);
  const chain = A?.booklet_chain;
  const specific = (L?.matches ?? []).filter((m) => !m.is_decoy_hit).map((m) => m.question_id);

  return (
    <>
      <BentoGrid template="hub">
        <Tile area="title" label="Verdict">
          <TileLabel>Forensic Lab</TileLabel>
          <h1 className="display text-[1.5rem] md:text-display-md">
            What leaked, and from which copy
          </h1>
          <div className="mt-1">
            <EngineLine />
          </div>
          <div className="mt-4">
            {!selected ? (
              <EmptyState title="No leak yet">Upload a photo, PDF or text to start.</EmptyState>
            ) : !L ? (
              <LoadingTile className="h-20" />
            ) : L.status === "processing" ? (
              <div className="flex items-center gap-3">
                <span className="spinner" aria-hidden />
                <AnimatePresence mode="wait">
                  <motion.span
                    key={step}
                    initial={{ opacity: 0, y: 4 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    className="text-umber"
                  >
                    {STEPS[step]}…
                  </motion.span>
                </AnimatePresence>
              </div>
            ) : L.status === "failed" ? (
              <StatusChip
                tone="amber"
                size="md"
                label={`Could not read this item: ${L.error ?? "unknown error"}`}
              />
            ) : (
              <motion.div initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }}>
                <StatusChip
                  tone={verdictTone[L.verdict?.label ?? "inconclusive"] ?? "neutral"}
                  size="md"
                  label={L.verdict?.label_text ?? "No verdict"}
                />
                <p className="mt-2 max-w-prose text-sm">{L.verdict?.reason}</p>
                <p className="mt-2 text-xs text-umber">
                  {L.source}
                  {L.source_ref ? ` · ${L.source_ref}` : ""} · first seen{" "}
                  {formatIST(L.first_seen_at)} · SHA-256 {L.sha256.slice(0, 12)}…
                </p>
              </motion.div>
            )}
          </div>
          {list.length > 0 && (
            <label className="mt-4 block text-xs text-umber">
              Item
              <select
                value={selected ?? ""}
                onChange={(e) => select(e.target.value)}
                className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-2 text-sm text-ink md:h-9"
              >
                {list.map((l) => (
                  <option key={l.leak_id} value={l.leak_id}>
                    {formatIST(l.first_seen_at)} · {l.source}
                    {l.source_ref ? ` ${l.source_ref.slice(0, 28)}` : ""} ·{" "}
                    {l.verdict?.label_text ?? l.status}
                  </option>
                ))}
              </select>
            </label>
          )}
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Question positions">
          <Scene3D
            scene="helix"
            props={{ beads, phase: L?.leak_id }}
            label={`${counts.total} matched positions, ${counts.version} with a readable version, ${counts.decoy} decoys`}
            fallback={<HelixFallback lit={counts.total} />}
          />
          <ul className="absolute bottom-3 left-3 right-3 flex flex-wrap gap-1.5 text-[11px]">
            <li className="flex items-center gap-1.5 rounded-full bg-paper-50/90 px-2 py-0.5">
              <span className="size-2.5 rounded-full bg-moss" />{" "}
              {counts.total - counts.generic - counts.decoy} matched
            </li>
            <li className="flex items-center gap-1.5 rounded-full bg-paper-50/90 px-2 py-0.5">
              <span className="size-2.5 rounded-full bg-steel" /> {counts.version} version read
            </li>
            <li className="flex items-center gap-1.5 rounded-full bg-paper-50/90 px-2 py-0.5">
              <span className="size-2.5 rotate-45 bg-ink" /> {counts.decoy} decoy
            </li>
            <li className="flex items-center gap-1.5 rounded-full bg-paper-50/90 px-2 py-0.5">
              <span className="size-2.5 rounded-full bg-mist ring-1 ring-umber/30" />{" "}
              {counts.generic} generic
            </li>
          </ul>
        </Tile>

        <Tile area="card" label="Leads">
          <TileLabel>Ranked leads</TileLabel>
          <NoticeBanner className="mb-3" />
          {!done ? (
            <LoadingTile className="h-28" label="Waiting for the match" />
          ) : att.error ? (
            <ErrorState error={att.error} onRetry={() => att.refetch()} />
          ) : A ? (
            <>
              {A.booklet_chain && A.status !== "lead" && (
                <p className="mb-2 text-sm">
                  This is a page of a printed booklet: no insider copy explains it. Follow the
                  booklet chain to the envelope and who handled it.
                </p>
              )}
              <div className="mb-2 flex items-center gap-2">
                <StatusChip tone={attributionTone[A.status] ?? "neutral"} label={A.status_label} />
                <span className="text-xs text-umber">threshold log10 LR {A.tau_log10}</span>
              </div>
              <ol className="flex flex-col gap-2">
                {A.ranked.slice(0, 3).map((r, i) => {
                  const lead = A.status === "lead" && i === 0;
                  return (
                    <motion.li
                      key={r.user_code}
                      initial={{ opacity: 0, x: -8 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.08 }}
                      className={cn(
                        "rounded-xl border p-2.5",
                        lead ? "border-ink" : "border-ink/10",
                      )}
                    >
                      <div className="flex items-center gap-2">
                        <span className="text-xs tabular-nums text-umber">#{r.rank}</span>
                        <span className="font-mono font-medium">{r.user_code}</span>
                        {r.coalition_flag && <StatusChip tone="amber" label="Possible group" />}
                        <span className="ml-auto text-sm tabular-nums">
                          log10 LR {r.log10_lr.toFixed(2)}
                        </span>
                      </div>
                      <div
                        className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-mist"
                        aria-hidden
                      >
                        <motion.div
                          className={cn("h-full", lead ? "bg-ink" : "bg-umber/60")}
                          initial={{ width: 0 }}
                          animate={{
                            width: `${Math.max(2, Math.min(100, (r.log10_lr / Math.max(A.tau_log10 ?? 3, 1) / 3) * 100))}%`,
                          }}
                        />
                      </div>
                      <p className="mt-1.5 text-[11px] text-umber">
                        versions {times(r.contributions.variants_log10)} · option order{" "}
                        {times(r.contributions.option_order_log10)} · decoy{" "}
                        {times(r.contributions.decoy_log10)} · behaviour{" "}
                        {times(r.contributions.prior_log10)} · coverage{" "}
                        {Math.round(r.coverage * 100)}%
                      </p>
                      {lead && askFor !== r.user_code && (
                        <button
                          type="button"
                          onClick={() => {
                            setAskFor(r.user_code);
                            setWhy(
                              `Top lead (log10 LR ${r.log10_lr.toFixed(1)}) on leak ${L?.leak_id.slice(0, 8)}`,
                            );
                          }}
                          className="mt-1.5 min-h-9 text-xs underline underline-offset-2"
                        >
                          Ask two officials to reveal who {r.user_code} is
                        </button>
                      )}
                      {askFor === r.user_code && (
                        <form
                          className="mt-2 flex flex-col gap-1.5"
                          onSubmit={(e) => {
                            e.preventDefault();
                            ask.mutate(
                              { user_code: r.user_code, reason: why, leak_id: L?.leak_id ?? null },
                              { onSuccess: () => setAskFor(null) },
                            );
                          }}
                        >
                          <input
                            value={why}
                            onChange={(e) => setWhy(e.target.value)}
                            minLength={10}
                            required
                            aria-label="Reason"
                            className="h-9 rounded-lg border border-ink/20 bg-paper px-2 text-xs"
                          />
                          <div className="flex gap-2">
                            <Button size="sm" type="submit" loading={ask.isPending}>
                              Send request
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              type="button"
                              onClick={() => setAskFor(null)}
                            >
                              Cancel
                            </Button>
                          </div>
                          {ask.error && <p className="text-xs">{(ask.error as Error).message}</p>}
                        </form>
                      )}
                    </motion.li>
                  );
                })}
              </ol>
              {A.ranked.length > 0 && (
                <div className="mt-3">
                  <TileLabel className="mb-2">Identity requests</TileLabel>
                  <RevealList codes={A.ranked.map((r) => r.user_code)} max={3} />
                </div>
              )}
            </>
          ) : null}
        </Tile>

        <Tile area="text" label="Booklet chain">
          <TileLabel>Booklet chain</TileLabel>
          {chain ? (
            <ol className="relative flex flex-col gap-2 border-l-2 border-ink/20 pl-4 text-sm">
              <li>
                <span className="font-mono font-medium">Booklet {chain.booklet.booklet_id}</span>
                <span className="text-umber">
                  {" "}
                  · set {chain.booklet.set_code}
                  {L?.decoded.qr_valid ? " · signed QR valid" : ""}
                  {L?.decoded.typography_booklet_id === chain.booklet.booklet_id
                    ? L?.decoded.booklet_source === "typography"
                      ? " · read from the typography pattern (no QR)"
                      : " · typography pattern agrees"
                    : ""}
                  {L?.order_set ? ` · order matches set ${L.order_set}` : ""}
                </span>
              </li>
              <li>
                <span className="font-mono">{chain.envelope.packet_id}</span>{" "}
                <StatusChip
                  tone={packetTone[chain.envelope.status] ?? "neutral"}
                  label={chain.envelope.status_label}
                />
              </li>
              <li>
                {chain.booklet.centre_name}, room {chain.booklet.room}
              </li>
              <li className="text-umber">
                Handled by{" "}
                {chain.handlers.length
                  ? chain.handlers
                      .map((h) => `${h.user_code} (${h.checkpoint_names.join(", ")})`)
                      .join("; ")
                  : "no scans yet"}
              </li>
            </ol>
          ) : (
            <EmptyState
              title={
                L?.decoded.qr_valid === false
                  ? "QR found, signature invalid"
                  : "No booklet ID in this item"
              }
            >
              Booklet photos decode to a booklet, envelope, centre and room.
            </EmptyState>
          )}
        </Tile>

        <Tile area="media" label="The item">
          <TileLabel>The item</TileLabel>
          {preview.url ? (
            <img
              src={preview.url}
              alt="The leaked item as received"
              className="max-h-64 w-full rounded-lg border border-ink/10 object-contain"
            />
          ) : L?.file_url ? (
            <LoadingTile className="h-40" />
          ) : (
            <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded-lg bg-paper p-3 font-mono text-xs">
              {L?.ocr_text ?? "—"}
            </pre>
          )}
        </Tile>

        <Tile area="body" label="Text read">
          <TileLabel>
            Text read {L?.leak_questions != null ? `· ${L.leak_questions} questions found` : ""}
          </TileLabel>
          <pre className="max-h-48 overflow-auto whitespace-pre-wrap font-mono text-[11px] text-umber">
            {L?.ocr_text || "—"}
          </pre>
        </Tile>

        <Tile area="cta" variant="dark" stickyMobile label="Actions">
          <Uploader onUploaded={select} />
          <div className="mt-3 grid grid-cols-2 gap-2 max-md:hidden">
            <Button
              variant="ghost"
              className="border-paper/30 text-paper hover:bg-paper/10"
              disabled={!done || !specific.length || quarantine.isPending}
              onClick={() =>
                L &&
                quarantine.mutate({
                  question_ids: specific,
                  include_family: true,
                  reason: `Matched in leak ${L.leak_id.slice(0, 8)}`,
                  leak_id: L.leak_id,
                })
              }
            >
              Send to Phoenix
            </Button>
            <Button
              variant="ghost"
              className="border-paper/30 text-paper hover:bg-paper/10"
              disabled={!done}
              onClick={() => L && openPdf(evidenceUrl(L.leak_id))}
            >
              Export evidence
            </Button>
          </div>
          {quarantine.data && (
            <p className="mt-2 text-xs text-paper/80">
              Quarantined {quarantine.data.quarantined.length} questions in{" "}
              {quarantine.data.families.length} families. Rebuild in Phoenix.
            </p>
          )}
        </Tile>
      </BentoGrid>

      <WorkArea
        title="Matches"
        actions={
          L?.engine ? (
            <span className="text-xs text-umber">
              {L.engine === "tfidf"
                ? "Matching: local text model"
                : "Matching: multilingual embeddings"}
            </span>
          ) : undefined
        }
      >
        {L && done ? (
          <DataTable
            columns={matchColumns}
            rows={L.matches}
            rowKey={(m) => `${m.leak_q_index}-${m.question_id}`}
            caption="Leaked questions matched to our bank"
            empty={<EmptyState title="No question matched our bank" />}
          />
        ) : (
          <LoadingTile className="h-32" />
        )}
        <p className="mt-3 flex items-center gap-2 text-xs text-umber">
          <StatusMark tone="neutral" /> Guessability is the closest match to public guide-book
          material; generic items count for little.
        </p>
      </WorkArea>
    </>
  );
}
