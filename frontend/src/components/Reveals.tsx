/**
 * Name reveal panel: who asked to see which code's identity, why, and the two
 * official decisions. Officials approve or reject; investigators and HQ open an
 * approved identity (each view is logged). Shared by Command Centre and Forensic Lab.
 */
import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "@/auth/AuthProvider";
import { useDecideReveal, useReveals, useShowIdentity, type Identity } from "@/api/privacy";
import { Button } from "./Button";
import { EmptyState, LoadingTile } from "./States";
import { StatusChip } from "./StatusChip";
import { formatIST } from "@/lib/format";
import type { Tone } from "@/lib/status";

const tone: Record<string, Tone> = { pending: "amber", approved: "ok", rejected: "neutral" };

export function RevealList({ codes, max = 8 }: { codes?: string[]; max?: number }) {
  const { user } = useAuth();
  const reveals = useReveals();
  const decide = useDecideReveal();
  const show = useShowIdentity();
  const [shown, setShown] = useState<Record<string, Identity>>({});
  const official = user?.role === "official";
  const desk = user?.role === "investigator" || user?.role === "admin";
  const rows = (reveals.data ?? [])
    .filter((r) => !codes || codes.includes(r.user_code))
    .slice(0, max);

  if (reveals.isLoading) return <LoadingTile className="h-20" />;
  if (!rows.length) return <EmptyState title="No identity requests" />;
  return (
    <ul className="flex flex-col gap-2">
      {rows.map((r) => {
        const mine = r.approvals.find((a) => a.approver_code === user?.code);
        const who = shown[r.id];
        return (
          <li key={r.id} className="rounded-xl border border-ink/10 p-3 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono font-medium">{r.user_code}</span>
              <StatusChip tone={tone[r.status] ?? "neutral"} label={r.status_label} />
              <span className="ml-auto text-xs text-umber">
                asked by {r.requested_by} · {formatIST(r.created_at)}
              </span>
            </div>
            <p className="mt-1 text-umber">{r.reason}</p>
            <p className="mt-1 text-xs text-umber">
              {r.approvals.length
                ? r.approvals
                    .map(
                      (a) =>
                        `${a.approver_code} ${a.decision === "approve" ? "approved" : "rejected"}`,
                    )
                    .join(" · ")
                : "No official has decided yet"}
            </p>
            {official && r.status === "pending" && !mine && (
              <div className="mt-2 flex gap-2">
                <Button
                  size="sm"
                  loading={decide.isPending}
                  onClick={() => decide.mutate({ id: r.id, decision: "approve" })}
                >
                  Approve
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => decide.mutate({ id: r.id, decision: "reject" })}
                >
                  Reject
                </Button>
              </div>
            )}
            {desk && r.status === "approved" && !who && (
              <Button
                size="sm"
                variant="secondary"
                className="mt-2"
                loading={show.isPending}
                onClick={() =>
                  show.mutate(r.id, { onSuccess: (d) => setShown((s) => ({ ...s, [r.id]: d })) })
                }
              >
                Show identity (logged)
              </Button>
            )}
            <AnimatePresence>
              {who && (
                <motion.dl
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: "auto" }}
                  className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 rounded-lg bg-paper p-2 text-xs"
                >
                  <dt className="text-umber">Staff id</dt>
                  <dd className="font-mono">{who.staff_id}</dd>
                  <dt className="text-umber">Name</dt>
                  <dd>{who.name}</dd>
                  <dt className="text-umber">Unit</dt>
                  <dd>{who.unit}</dd>
                  <dt className="text-umber">Engagement</dt>
                  <dd>{who.engagement}</dd>
                  <dt className="col-span-2 mt-1 text-umber">{who.note}</dt>
                </motion.dl>
              )}
            </AnimatePresence>
          </li>
        );
      })}
    </ul>
  );
}
