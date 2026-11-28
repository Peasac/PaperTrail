/**
 * Phoenix (guide module 7). Owner: P2. Template: ledger.
 * Quarantine leaked questions with their families, rebuild through the Risk Compiler,
 * check the blueprint, get two approvals, and read the scope advisor.
 * Data: GET /papers, GET /papers/{id}, GET/POST /phoenix/quarantine, POST /phoenix/rebuild/{id},
 * POST /papers/{id}/approve.
 */
import { useMemo, useState, type FormEvent } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "@/auth/AuthProvider";
import type { Schemas } from "@/api/client";
import {
  useApprove,
  usePaper,
  usePapers,
  useQuarantine,
  useQuarantineItems,
  useRebuild,
  type AdvisorInputs,
  type RebuildOut,
} from "@/api/compiler";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { RebuildFallback } from "@/components/SceneFallbacks";
import { StatTile } from "@/components/StatTile";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { cn } from "@/lib/cn";
import { formatIST, pct } from "@/lib/format";
import { paperTone, type Tone } from "@/lib/status";

type PaperQuestion = Schemas["PaperQuestion"];

const recTone: Record<string, Tone> = {
  replace: "ok",
  score_out: "info",
  retest_centre: "amber",
  full_cancellation: "red",
  postpone: "amber",
};

const SCORE_LABELS: Record<string, string> = {
  exposed_share: "Share exposed",
  spread: "How far it spread",
  source_position: "Where the source sat",
  beneficiaries: "Beneficiaries hidden",
  calendar_cost: "Calendar pressure",
};

function QuestionCell({ q, mark }: { q: PaperQuestion; mark?: "out" | "in" }) {
  return (
    <div
      className={cn(
        "flex items-center gap-2 rounded-lg border px-2 py-1.5 text-sm",
        mark === "out" && "border-ink bg-ink text-paper",
        mark === "in" && "border-moss bg-moss/30",
        !mark && "border-ink/10",
      )}
    >
      <span className="font-mono text-xs">{q.code}</span>
      <span className={cn("truncate", mark === "out" ? "text-paper/80" : "text-umber")}>
        {q.topic}
      </span>
      {mark && (
        <span className="ml-auto text-[11px] font-medium">
          {mark === "out" ? "removed" : "added"}
        </span>
      )}
    </div>
  );
}

export default function PhoenixPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const isOfficial = user?.role === "official";
  const canQuarantine = user?.role === "admin" || user?.role === "investigator";
  const papers = usePapers();
  const quarantine = useQuarantine();
  const doQuarantine = useQuarantineItems();
  const rebuild = useRebuild();
  const approve = useApprove();
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [reason, setReason] = useState("Matched in a leaked copy");
  const [inputs, setInputs] = useState<AdvisorInputs>({
    spread: "one_centre",
    beneficiaries_identifiable: true,
    days_to_admission: 30,
  });
  const [result, setResult] = useState<RebuildOut | null>(null);

  const list = papers.data ?? [];
  const signed = list.find((p) => p.status === "signed") ?? null;
  // the draft that a rebuild produced (survives a reload: newest draft built from a signed paper)
  const latestDraft = list.find((p) => p.status === "draft") ?? null;
  const oldId = result?.old_paper.id ?? signed?.id ?? null;
  const old = usePaper(oldId);
  const newId = result?.new_paper?.id ?? (latestDraft && old.data ? latestDraft.id : null);
  const fresh = usePaper(newId);
  const draft = fresh.data && fresh.data.parent_paper_id === oldId ? fresh.data : null;

  const quarantined = useMemo(
    () => new Set((quarantine.data ?? []).map((q) => q.question_id)),
    [quarantine.data],
  );
  const oldQs = old.data?.questions ?? [];
  const removedSlots = oldQs
    .map((q, i) => (quarantined.has(q.question_id) ? i : -1))
    .filter((i) => i >= 0);
  const added = new Set(
    draft ? draft.question_ids.filter((i) => !old.data?.question_ids.includes(i)) : [],
  );
  const removed = new Set(
    draft
      ? oldQs.filter((q) => !draft.question_ids.includes(q.question_id)).map((q) => q.question_id)
      : [],
  );
  const yes = draft?.approvals.filter((a) => a.decision === "approve").length ?? 0;
  const mine = draft?.approvals.find((a) => a.approver_code === user?.code);

  const toggle = (id: string) =>
    setPicked((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });

  const submitQuarantine = (e: FormEvent) => {
    e.preventDefault();
    if (!picked.size) return;
    doQuarantine.mutate(
      { question_ids: [...picked], include_family: true, reason, leak_id: null },
      { onSuccess: () => setPicked(new Set()) },
    );
  };

  const runRebuild = () => {
    if (!oldId) return;
    rebuild.mutate({ paperId: oldId, inputs }, { onSuccess: (out) => setResult(out) });
  };

  const onPaper = (quarantine.data ?? []).filter((q) => q.on_signed_paper);
  const advisor = result?.advisor;
  const check = result?.blueprint_check;

  return (
    <>
      <BentoGrid template="ledger">
        <Tile area="title" label="Phoenix">
          <TileLabel>Phoenix</TileLabel>
          <h1 className="display text-[1.6rem] md:text-display-md">Rebuild instead of cancel</h1>
          <p className="mt-2 max-w-prose text-umber">
            Leaked questions and their whole families leave the paper. The Risk Compiler swaps in
            unexposed ones of the same subject and difficulty, and two officials sign the new
            version.
          </p>
          <div className="mt-5 grid grid-cols-2 gap-4">
            <StatTile
              size="md"
              label="Quarantined"
              value={quarantine.data?.length ?? "—"}
              sub={`${new Set((quarantine.data ?? []).map((q) => q.family_id)).size} families`}
            />
            <StatTile
              size="md"
              label="On the signed paper"
              value={onPaper.length}
              sub={signed ? `paper v${signed.version}` : "no signed paper"}
            />
          </div>
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Rebuild">
          <Scene3D
            scene="rebuild"
            props={{
              total: oldQs.length || 45,
              removed: removedSlots,
              rebuilt: !!draft,
              phase: draft?.id ?? "none",
            }}
            label={`${removedSlots.length} questions lifted out of the paper${draft ? `, ${added.size} replacements in` : ""}`}
            fallback={<RebuildFallback removed={removedSlots} />}
          />
          <div className="absolute bottom-4 left-4 right-4 flex flex-wrap gap-2">
            {removedSlots.length ? (
              <StatusChip
                tone="amber"
                size="md"
                label={`${removedSlots.length} leaked questions on v${old.data?.version ?? "?"}`}
              />
            ) : (
              <StatusChip tone="ok" size="md" label="No leaked question on the paper" />
            )}
            {draft && (
              <StatusChip
                tone="ok"
                size="md"
                label={`v${draft.version}: ${added.size} replaced, ${draft.question_ids.length - added.size} kept`}
              />
            )}
          </div>
        </Tile>

        <Tile area="card" label="Advisor">
          <TileLabel>Scope advisor</TileLabel>
          {advisor ? (
            <AnimatePresence mode="wait">
              <motion.div
                key={advisor.recommendation}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
              >
                <StatusChip
                  tone={recTone[advisor.recommendation] ?? "neutral"}
                  size="md"
                  label={advisor.recommendation_label}
                />
                <p className="mt-3 text-sm">{advisor.explanation}</p>
                <dl className="mt-3 flex flex-col gap-1.5">
                  {Object.entries(advisor.scores).map(([k, v]) => (
                    <div
                      key={k}
                      className="grid grid-cols-[1fr_88px_32px] items-center gap-2 text-xs"
                    >
                      <dt className="text-umber">{SCORE_LABELS[k] ?? k}</dt>
                      <dd className="h-1.5 overflow-hidden rounded-full bg-mist" aria-hidden>
                        <motion.div
                          className="h-full bg-umber"
                          initial={{ width: 0 }}
                          animate={{ width: `${Math.round(v * 100)}%` }}
                        />
                      </dd>
                      <dd className="text-right tabular-nums">{v.toFixed(2)}</dd>
                    </div>
                  ))}
                </dl>
                <ul className="mt-3 list-disc pl-4 text-xs text-umber">
                  {advisor.tests.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </motion.div>
            </AnimatePresence>
          ) : (
            <EmptyState title="Rebuild to get advice">
              Five tests from the Supreme Court&apos;s 2024 reasoning: share exposed, spread,
              source, beneficiaries and the admission calendar.
            </EmptyState>
          )}
        </Tile>

        <Tile area="text" label="Blueprint check">
          <TileLabel>Blueprint check</TileLabel>
          {check ? (
            <ul className="flex flex-col gap-1.5 text-sm">
              {check.details.map((c) => (
                <li key={c.rule} className="flex items-baseline gap-2">
                  <StatusMark tone={c.ok ? "ok" : "red"} />
                  <span className="font-medium">{c.rule}</span>
                  <span className="ml-auto text-right text-umber">{c.value}</span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState title="Runs with every rebuild" />
          )}
          {draft && (
            <div className="mt-4 border-t border-ink/10 pt-3">
              <TileLabel className="mb-2">Approvals for v{draft.version}</TileLabel>
              <div className="flex items-center gap-2 text-sm">
                <span className="text-2xl font-medium tabular-nums">
                  {draft.status === "signed" ? 2 : yes}
                </span>
                <span className="text-umber">of 2</span>
                <StatusChip
                  tone={paperTone[draft.status] ?? "neutral"}
                  label={draft.status_label}
                />
              </div>
              {draft.status === "signed" && signed?.id === draft.id && (
                <p className="mt-2 text-xs text-umber">
                  Signed. The old version was revoked in the ledger.
                </p>
              )}
            </div>
          )}
        </Tile>

        <Tile area="cta" variant="dark" stickyMobile label="Actions">
          {isOfficial ? (
            draft && draft.status === "draft" ? (
              mine ? (
                <p className="text-sm text-paper/90">
                  Your decision is recorded. A second official must approve.
                </p>
              ) : (
                <Button
                  variant="secondary"
                  size="lg"
                  full
                  loading={approve.isPending}
                  onClick={() => approve.mutate({ id: draft.id, decision: "approve" })}
                >
                  Approve v{draft.version}
                </Button>
              )
            ) : (
              <p className="text-sm text-paper/90">No rebuilt draft waiting for approval.</p>
            )
          ) : (
            <div className="flex flex-col gap-3">
              <div className="grid grid-cols-2 gap-2 text-xs text-paper/80 max-md:hidden">
                <label className="col-span-2">
                  Spread
                  <select
                    value={inputs.spread}
                    onChange={(e) =>
                      setInputs({ ...inputs, spread: e.target.value as AdvisorInputs["spread"] })
                    }
                    className="mt-1 h-9 w-full rounded-lg bg-paper-50 px-2 text-sm text-ink"
                  >
                    <option value="one_centre">One centre</option>
                    <option value="several_centres">Several centres</option>
                    <option value="national">National</option>
                  </select>
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={inputs.beneficiaries_identifiable ?? true}
                    onChange={(e) =>
                      setInputs({ ...inputs, beneficiaries_identifiable: e.target.checked })
                    }
                  />
                  Beneficiaries known
                </label>
                <label>
                  Days to admission
                  <input
                    type="number"
                    min={0}
                    max={365}
                    value={inputs.days_to_admission ?? 30}
                    onChange={(e) => setInputs({ ...inputs, days_to_admission: +e.target.value })}
                    className="mt-1 h-9 w-full rounded-lg bg-paper-50 px-2 text-sm text-ink"
                  />
                </label>
              </div>
              <Button
                variant="secondary"
                size="lg"
                full
                disabled={!isAdmin || !oldId}
                loading={rebuild.isPending}
                onClick={runRebuild}
              >
                Rebuild paper
              </Button>
              {!isAdmin && <p className="text-xs text-paper/70">Only HQ can rebuild.</p>}
              {rebuild.error && (
                <p className="text-sm text-paper">{(rebuild.error as Error).message}</p>
              )}
            </div>
          )}
        </Tile>
      </BentoGrid>

      {canQuarantine && signed && (
        <WorkArea
          title={`Quarantine from v${signed.version}`}
          actions={
            <span className="text-sm text-umber">
              {picked.size} selected · families go with them
            </span>
          }
        >
          <form onSubmit={submitQuarantine} className="flex flex-col gap-3">
            {old.isLoading ? (
              <LoadingTile className="h-32" />
            ) : (
              <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 xl:grid-cols-3">
                {oldQs.map((q) => {
                  const isOut = quarantined.has(q.question_id);
                  return (
                    <label
                      key={q.question_id}
                      className={cn(
                        "flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border px-2 text-sm",
                        isOut
                          ? "cursor-default border-ink bg-ink text-paper"
                          : picked.has(q.question_id)
                            ? "border-umber bg-paper"
                            : "border-ink/10",
                      )}
                    >
                      <input
                        type="checkbox"
                        disabled={isOut}
                        checked={isOut || picked.has(q.question_id)}
                        onChange={() => toggle(q.question_id)}
                      />
                      <span className="font-mono text-xs">{q.code}</span>
                      <span className={cn("truncate", isOut ? "text-paper/80" : "text-umber")}>
                        {q.topic}
                      </span>
                      {isOut && <span className="ml-auto text-[11px]">quarantined</span>}
                    </label>
                  );
                })}
              </div>
            )}
            <div className="flex flex-wrap items-end gap-2">
              <label className="min-w-64 flex-1 text-sm">
                Reason
                <input
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  minLength={3}
                  required
                  className="mt-1 h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-3"
                />
              </label>
              <Button type="submit" disabled={!picked.size} loading={doQuarantine.isPending}>
                Quarantine {picked.size || ""} with families
              </Button>
            </div>
            {doQuarantine.data && (
              <p className="text-sm text-umber">
                Quarantined {doQuarantine.data.quarantined.length} questions in{" "}
                {doQuarantine.data.families.length} families.
              </p>
            )}
          </form>
        </WorkArea>
      )}

      <WorkArea title="Old and new, side by side">
        {old.error ? (
          <ErrorState error={old.error} />
        ) : !draft ? (
          <EmptyState title="No rebuilt version yet">
            Quarantine leaked questions, then rebuild.
          </EmptyState>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <h3 className="mb-2 flex items-center gap-2 text-sm font-medium">
                v{old.data?.version}{" "}
                <StatusChip
                  tone={paperTone[old.data?.status ?? "draft"] ?? "neutral"}
                  label={old.data?.status_label ?? ""}
                />
                <span className="text-umber">
                  worst {pct(old.data?.worst_exposure_pct ?? 0, 1)}
                </span>
              </h3>
              <div className="flex flex-col gap-1">
                {oldQs
                  .filter((q) => removed.has(q.question_id))
                  .map((q) => (
                    <QuestionCell key={q.question_id} q={q} mark="out" />
                  ))}
                <p className="mt-1 text-xs text-umber">
                  + {oldQs.length - removed.size} unchanged questions
                </p>
              </div>
            </div>
            <div>
              <h3 className="mb-2 flex items-center gap-2 text-sm font-medium">
                v{draft.version}{" "}
                <StatusChip
                  tone={paperTone[draft.status] ?? "neutral"}
                  label={draft.status_label}
                />
                <span className="text-umber">
                  worst {pct(draft.worst_exposure_pct ?? 0, 1)} · {formatIST(draft.created_at)}
                </span>
              </h3>
              <div className="flex flex-col gap-1">
                {draft.questions
                  .filter((q) => added.has(q.question_id))
                  .map((q, i) => (
                    <motion.div
                      key={q.question_id}
                      initial={{ opacity: 0, x: 8 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.15 + i * 0.06 }}
                    >
                      <QuestionCell q={q} mark="in" />
                    </motion.div>
                  ))}
                <p className="mt-1 text-xs text-umber">
                  + {draft.questions.length - added.size} unchanged questions
                </p>
              </div>
            </div>
          </div>
        )}
      </WorkArea>
    </>
  );
}
