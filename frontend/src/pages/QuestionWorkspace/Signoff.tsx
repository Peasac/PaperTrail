/**
 * Expert sign-off: the setter who wrote a question checks that its versions are equally hard
 * before the codebook may use them. Owner: P2.
 */
import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useSignoff, useSignoffQueue } from "@/api/dna";
import { WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { EmptyState, LoadingTile } from "@/components/States";
import { StatusChip } from "@/components/StatusChip";
import { cn } from "@/lib/cn";
import { sup } from "@/lib/sup";

const LETTERS = "ABCD";

export function SignoffQueue() {
  const queue = useSignoffQueue();
  const act = useSignoff();
  const [noteFor, setNoteFor] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const items = queue.data ?? [];

  return (
    <WorkArea
      title="Versions to sign off"
      actions={
        <StatusChip
          tone={items.length ? "amber" : "ok"}
          label={items.length ? `${items.length} waiting` : "All signed off"}
        />
      }
    >
      <p className="mb-3 max-w-prose text-sm text-umber">
        Each version must be as hard as the others: same steps, similar numbers, the same traps in
        the options. Until you sign off, everyone gets version 1 and the versions carry no weight in
        attribution.
      </p>
      {queue.isLoading ? (
        <LoadingTile className="h-40" />
      ) : !items.length ? (
        <EmptyState title="Nothing waiting" />
      ) : (
        <ul className="flex flex-col gap-4">
          <AnimatePresence initial={false}>
            {items.map((q) => (
              <motion.li
                key={q.question_id}
                layout
                exit={{ opacity: 0, x: 30 }}
                className="rounded-xl border border-ink/10 p-4"
              >
                <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-mono font-medium">{q.code}</span>
                  <span className="text-umber">
                    {q.subject} · {q.topic} · difficulty {q.difficulty}
                  </span>
                </div>
                <div
                  className={cn(
                    "grid gap-3",
                    q.versions.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2",
                  )}
                >
                  {q.versions.map((v) => (
                    <div key={v.variant_index} className="rounded-lg bg-paper p-3 text-sm">
                      <div className="mb-1 text-micro uppercase tracking-[0.12em] text-umber">
                        Version {v.variant_index + 1}
                      </div>
                      <p>{sup(v.text)}</p>
                      <ol className="mt-2 flex flex-col gap-0.5 text-xs">
                        {v.options.map((o, i) => (
                          <li key={i} className={cn(i === v.answer && "font-semibold")}>
                            ({LETTERS[i]}) {sup(o)}
                            {i === v.answer ? "  · answer" : ""}
                          </li>
                        ))}
                      </ol>
                    </div>
                  ))}
                </div>
                {q.notes.length > 0 && (
                  <p className="mt-2 text-xs text-umber">Earlier notes: {q.notes.join(" · ")}</p>
                )}
                {noteFor === q.question_id ? (
                  <form
                    className="mt-3 flex flex-wrap gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      act.mutate(
                        { id: q.question_id, decision: "revise", note },
                        { onSuccess: () => setNoteFor(null) },
                      );
                    }}
                  >
                    <input
                      value={note}
                      onChange={(e) => setNote(e.target.value)}
                      required
                      placeholder="What needs changing?"
                      className="h-10 min-w-64 flex-1 rounded-lg border border-ink/20 bg-paper-50 px-3 text-sm"
                    />
                    <Button size="sm" type="submit" loading={act.isPending}>
                      Send back
                    </Button>
                  </form>
                ) : (
                  <div className="mt-3 flex gap-2">
                    <Button
                      size="sm"
                      loading={act.isPending}
                      onClick={() => act.mutate({ id: q.question_id, decision: "approve" })}
                    >
                      Equal difficulty: sign off
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setNoteFor(q.question_id);
                        setNote("");
                      }}
                    >
                      Needs a change
                    </Button>
                  </div>
                )}
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
      )}
    </WorkArea>
  );
}
