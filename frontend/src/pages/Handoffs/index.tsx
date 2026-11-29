/**
 * Handoff receipts. Owner: P1. Template: ledger.
 * A block of questions moves setter -> translator -> approver. The sender records a hash of
 * the sealed block, the receiver confirms the same hash; both steps are ledger events.
 * Only blocks an approver has received enter the Risk Compiler's pool.
 * Data: GET /handoffs, POST /handoffs/send, POST /handoffs/{id}/receive.
 */
import { useMemo, useState } from "react";
import { useAuth } from "@/auth/AuthProvider";
import { ApiError } from "@/api/client";
import {
  useHandoffs,
  useReceiveHandoff,
  useSendHandoff,
  type HandoffRow,
  type HandoffsOut,
} from "@/api/handoff";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { DataTable, type Column } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { StatTile } from "@/components/StatTile";
import { StatusChip, StatusMark } from "@/components/StatusChip";
import { formatIST, shortHash } from "@/lib/format";
import type { Tone } from "@/lib/status";

const statusTone: Record<HandoffRow["status"], Tone> = {
  sent: "amber",
  received: "ok",
  returned: "red",
};

const STEPS = [
  { key: "setter", label: "Setter", sub: "writes the block" },
  { key: "to_translator", label: "Translator", sub: "adds Hindi" },
  { key: "to_approver", label: "Approver", sub: "admits it to the pool" },
] as const;

function ChainFallback({ d }: { d: HandoffsOut }) {
  const total = d.blocks_total;
  return (
    <div className="flex h-full flex-col justify-center gap-3 p-6 md:flex-row md:items-center md:gap-0">
      {STEPS.map((s, i) => {
        const got = s.key === "setter" ? total : (d.received[s.key] ?? 0);
        const waiting = s.key === "setter" ? 0 : (d.awaiting[s.key] ?? 0);
        return (
          <div key={s.key} className="flex items-center gap-0 md:flex-1">
            <div className="flex-1 rounded-tile border border-ink/15 bg-paper-50 p-4">
              <p className="text-micro font-semibold uppercase text-umber">{s.label}</p>
              <p className="display mt-1 text-[1.8rem] tabular-nums">{got}</p>
              <p className="text-xs text-umber">
                {s.key === "setter" ? "blocks written" : "blocks received"}
                {waiting > 0 && ` · ${waiting} awaiting receipt`}
              </p>
              <p className="mt-1 text-xs text-umber">{s.sub}</p>
            </div>
            {i < STEPS.length - 1 && (
              <span aria-hidden className="mx-2 hidden text-2xl text-umber md:block">
                →
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}

function errorText(e: unknown): string | null {
  if (!e) return null;
  return e instanceof ApiError || e instanceof Error ? e.message : "Something went wrong";
}

export default function HandoffsPage() {
  const { user } = useAuth();
  const q = useHandoffs();
  const send = useSendHandoff();
  const receive = useReceiveHandoff();
  const [last, setLast] = useState<{ ok: boolean; message: string; row: HandoffRow } | null>(null);

  const d = q.data;
  const rows = useMemo(() => d?.rows ?? [], [d]);
  const inbox = rows.filter((r) => r.to_code === user?.code && r.status === "sent");
  const waiting = rows.filter((r) => r.status === "sent");
  const desk = user?.role === "admin" || user?.role === "investigator";

  const confirm = (id: string) =>
    receive.mutate(id, {
      onSuccess: (out) => setLast({ ok: out.ok, message: out.message, row: out.handoff }),
    });

  const columns: Column<HandoffRow>[] = [
    {
      key: "block",
      header: "Block",
      render: (r) => <span className="font-mono">{r.block_id}</span>,
    },
    { key: "stage", header: "Step", render: (r) => r.stage_label },
    {
      key: "who",
      header: "From → to",
      render: (r) => (
        <span className="font-mono">
          {r.from_code} → {r.to_code}
        </span>
      ),
    },
    { key: "items", header: "Questions", render: (r) => r.items, hideOnPhone: true },
    {
      key: "hash",
      header: "Content hash",
      render: (r) => <span className="font-mono text-xs">{shortHash(r.content_hash, 8)}</span>,
      hideOnPhone: true,
    },
    {
      key: "seq",
      header: "Ledger",
      render: (r) => (
        <span className="font-mono text-xs">
          #{r.sent_seq}
          {r.received_seq != null && ` · #${r.received_seq}`}
        </span>
      ),
      hideOnPhone: true,
    },
    {
      key: "status",
      header: "Status",
      render: (r) => <StatusChip tone={statusTone[r.status]} label={r.status_label} />,
    },
    {
      key: "at",
      header: "Received",
      render: (r) => (r.received_at ? formatIST(r.received_at) : "—"),
      hideOnPhone: true,
    },
  ];

  return (
    <>
      <BentoGrid template="ledger">
        <Tile area="title" label="Handoff receipts">
          <TileLabel>Handoff receipts</TileLabel>
          <h1 className="display text-display-lg">Every handover, both sides</h1>
          <p className="mt-2 max-w-prose text-umber">
            A block goes from its setter to its translator and then to an approver. The sender
            records a hash of the sealed block, the receiver confirms the same hash, and both steps
            go into the ledger. Nobody reads question text to hand it on.
          </p>
          <div className="mt-5 grid grid-cols-2 gap-4">
            <StatTile
              size="md"
              label="Blocks in the pool"
              value={d ? `${d.blocks_ready.length}/${d.blocks_total}` : "—"}
              sub="received by an approver"
            />
            <StatTile
              size="md"
              label="Awaiting receipt"
              value={d ? Object.values(d.awaiting).reduce((a, n) => a + n, 0) : "—"}
              sub={desk ? waiting.map((r) => r.block_id).join(", ") || "none" : "across the chain"}
            />
          </div>
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Chain of handoffs">
          {d ? (
            <Scene3D
              scene="handoff"
              props={{
                total: d.blocks_total,
                toTranslator: d.received.to_translator ?? 0,
                toApprover: d.received.to_approver ?? 0,
                waiting: Object.values(d.awaiting).reduce((a, n) => a + n, 0),
              }}
              label={`Setter to translator to approver: ${d.blocks_ready.length} of ${d.blocks_total} blocks received by an approver`}
              fallback={<ChainFallback d={d} />}
            />
          ) : (
            <LoadingTile className="h-full" />
          )}
        </Tile>

        <Tile area="card" label="Your inbox">
          <TileLabel>Sent to you</TileLabel>
          {inbox.length ? (
            <ul className="flex flex-col gap-2">
              {inbox.map((r) => (
                <li key={r.id} className="flex flex-wrap items-center gap-2 text-sm">
                  <StatusMark tone="amber" />
                  <span className="font-mono">{r.block_id}</span>
                  <span className="text-umber">
                    from {r.from_code}, {r.items} questions
                  </span>
                  <Button
                    size="sm"
                    variant="secondary"
                    className="ml-auto"
                    loading={receive.isPending && receive.variables === r.id}
                    onClick={() => confirm(r.id)}
                  >
                    Confirm receipt
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              title={desk ? "HQ watches; it does not receive blocks" : "Nothing waiting for you"}
            />
          )}
          {errorText(receive.error) && (
            <p className="mt-2 text-sm text-umber">{errorText(receive.error)}</p>
          )}
        </Tile>

        <Tile area="text" label="Hand on">
          <TileLabel>Ready for you to hand on</TileLabel>
          {d?.can_send.length ? (
            <ul className="flex flex-col gap-2">
              {d.can_send.map((c) => (
                <li key={`${c.block_id}:${c.stage}`} className="flex items-center gap-2 text-sm">
                  <StatusMark tone="info" />
                  <span className="font-mono">{c.block_id}</span>
                  <span className="text-umber">to {c.to_code}</span>
                  <Button
                    size="sm"
                    variant="secondary"
                    className="ml-auto"
                    loading={send.isPending && send.variables?.block_id === c.block_id}
                    onClick={() => send.mutate({ block_id: c.block_id, to_code: c.to_code })}
                  >
                    Send
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState title="Nothing to hand on" />
          )}
          {errorText(send.error) && (
            <p className="mt-2 text-sm text-umber">{errorText(send.error)}</p>
          )}
        </Tile>

        <Tile area="cta" variant="dark" stickyMobile label="Last receipt">
          {last ? (
            <div className="flex flex-col gap-2 text-sm text-paper">
              <StatusChip
                tone={last.ok ? "ok" : "red"}
                size="md"
                label={last.ok ? "Hashes match" : "Content changed"}
              />
              <p>{last.message}</p>
              <p className="break-all font-mono text-[11px] text-paper/80">
                {last.row.content_hash}
              </p>
              <p className="font-mono text-[11px] text-paper/80">
                ledger #{last.row.sent_seq}
                {last.row.received_seq != null && ` and #${last.row.received_seq}`}
              </p>
            </div>
          ) : inbox[0] ? (
            <Button
              variant="secondary"
              size="lg"
              full
              loading={receive.isPending}
              onClick={() => confirm(inbox[0]!.id)}
            >
              Confirm {inbox[0].block_id} from {inbox[0].from_code}
            </Button>
          ) : (
            <p className="text-sm text-paper/90">
              Approvers: {d?.approvers.join(" and ") ?? "—"}. A block enters the pool when one of
              them confirms it.
            </p>
          )}
        </Tile>
      </BentoGrid>

      <WorkArea title={desk ? "All handoffs" : "Your handoffs"}>
        {q.error ? (
          <ErrorState error={q.error} onRetry={() => q.refetch()} />
        ) : d ? (
          <DataTable
            columns={columns}
            rows={rows}
            rowKey={(r) => r.id}
            caption="Handoff receipts"
            empty="No handoffs yet"
          />
        ) : (
          <LoadingTile className="h-40" />
        )}
      </WorkArea>
    </>
  );
}
