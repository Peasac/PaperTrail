/**
 * Ledger Explorer (guide screen 12). Owner: P1.
 * Timeline, verify, checkpoints and witness, and the DEMO_MODE tamper button.
 */
import { useState, type FormEvent } from "react";
import { useAuth } from "@/auth/AuthProvider";
import { useHealth } from "@/api/platform";
import {
  useCheckpoints,
  useCreateCheckpoint,
  useHolds,
  useLedger,
  useTamper,
  useVerify,
  type LedgerEvent,
  type LegalHold,
} from "@/api/ledger";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { CodeText, HashText } from "@/components/Codes";
import { DataTable, type Column } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { ChainFallback } from "@/components/SceneFallbacks";
import { StatTile } from "@/components/StatTile";
import { StatusChip } from "@/components/StatusChip";
import { compactJson, formatDateIST, formatIST } from "@/lib/format";
import { cn } from "@/lib/cn";

const PAGE = 25;

const HOLD_LABELS: Record<string, string> = {
  packet: "Packet",
  scan: "Scan record",
  alert: "Alert",
  leak_item: "Leak item",
  cctv_window: "CCTV footage",
};

const holdColumns: Column<LegalHold>[] = [
  { key: "what", header: "Record", render: (h) => HOLD_LABELS[h.object_type] ?? h.object_type },
  {
    key: "id",
    header: "Which",
    render: (h) =>
      h.object_type === "cctv_window" ? (
        <span className="font-mono text-xs">
          {h.object_id.split(":")[0]} ·{" "}
          {formatIST(h.object_id.split(":").slice(1).join(":").split("/")[0])}–
          {formatIST(h.object_id.split("/")[1])}
        </span>
      ) : (
        <span className="font-mono text-xs" title={h.object_id}>
          {h.object_id.length > 14 ? `${h.object_id.slice(0, 8)}…` : h.object_id}
        </span>
      ),
  },
  { key: "reason", header: "Why", render: (h) => <span className="text-sm">{h.reason}</span> },
  {
    key: "at",
    header: "Since",
    render: (h) => <span className="font-mono text-xs">{formatIST(h.created_at)}</span>,
  },
];

function chainWindow(checked: number, firstBad: number | null | undefined) {
  const max = 7;
  if (!checked) return { count: 1, badIndex: null as number | null, from: 0, to: 0 };
  if (firstBad) {
    const from = Math.max(1, firstBad - 3);
    const to = Math.min(checked, from + max - 1);
    return { count: to - from + 1, badIndex: firstBad - from, from, to };
  }
  const from = Math.max(1, checked - max + 1);
  return { count: checked - from + 1, badIndex: null, from, to: checked };
}

function TamperForm() {
  const tamper = useTamper();
  const verify = useVerify();
  const [seq, setSeq] = useState("2");
  const [armed, setArmed] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!armed) return setArmed(true);
    await tamper.mutateAsync({ seq: Number(seq), field: "payload", value: { edited: "by hand" } });
    setArmed(false);
    verify.refetch();
  };
  return (
    <form onSubmit={submit} className="flex flex-col gap-2">
      <p className="text-xs text-umber">
        Demo only: edits one row straight in the database, bypassing the ledger. Verify should then
        fail at that row.
      </p>
      <div className="flex gap-2">
        <label className="sr-only" htmlFor="tamper-seq">
          Event seq to edit
        </label>
        <input
          id="tamper-seq"
          type="number"
          min={1}
          value={seq}
          onChange={(e) => {
            setSeq(e.target.value);
            setArmed(false);
          }}
          className="h-11 w-24 rounded-xl border border-ink/20 bg-paper px-3 font-mono"
        />
        <Button
          type="submit"
          variant="danger"

          loading={tamper.isPending}
          className="flex-1"
        >
          {armed ? `Confirm: edit #${seq}` : "Edit a row"}
        </Button>
      </div>
      {tamper.error ? <ErrorState error={tamper.error} /> : null}
    </form>
  );
}

export default function LedgerExplorerPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const health = useHealth();
  const verify = useVerify();
  const checkpoints = useCheckpoints();
  const holds = useHolds();
  const createCp = useCreateCheckpoint();
  const [type, setType] = useState("");
  const [objectId, setObjectId] = useState("");
  const [pages, setPages] = useState<(number | undefined)[]>([undefined]);
  const toSeq = pages[pages.length - 1];
  const events = useLedger({
    order: "desc",
    limit: PAGE,
    to_seq: toSeq,
    type: type || undefined,
    object_id: objectId || undefined,
  });

  const v = verify.data;
  const win = chainWindow(v?.checked ?? 0, v?.first_bad_seq);
  const cps = checkpoints.data ?? [];
  const lastCp = cps[cps.length - 1];

  const statusChip = !v ? (
    <StatusChip tone="neutral" label="Checking chain" />
  ) : v.ok ? (
    <StatusChip tone="ok" size="md" label="Chain verified" />
  ) : v.first_bad_seq ? (
    <StatusChip tone="red" size="md" label={`Broken at seq ${v.first_bad_seq}`} />
  ) : (
    <StatusChip tone="red" size="md" label="Checkpoint mismatch" />
  );

  const columns: Column<LedgerEvent>[] = [
    {
      key: "seq",
      header: "Seq",
      render: (e) => <span className="font-mono">#{e.seq}</span>,
      className: "w-16",
    },
    {
      key: "at",
      header: "Time",
      render: (e) => (
        <span className="whitespace-nowrap font-mono text-xs">
          {formatDateIST(e.at)} {formatIST(e.at, true)}
        </span>
      ),
    },
    { key: "type", header: "Event", render: (e) => <CodeText>{e.type}</CodeText> },
    {
      key: "actor",
      header: "Actor",
      render: (e) =>
        e.actor_code ? (
          <CodeText>{e.actor_code}</CodeText>
        ) : (
          <span className="text-umber">system</span>
        ),
    },
    {
      key: "object",
      header: "Object",
      render: (e) => (
        <span className="text-xs">
          <span className="text-umber">{e.object_type}</span>{" "}
          <span className="font-mono" title={e.object_id}>
            {e.object_id.length > 14 ? `${e.object_id.slice(0, 8)}…` : e.object_id}
          </span>
        </span>
      ),
    },
    {
      key: "payload",
      header: "Payload",
      hideOnPhone: true,
      render: (e) => (
        <span
          className="line-clamp-2 max-w-xs break-all font-mono text-xs text-umber"
          title={compactJson(e.payload)}
        >
          {compactJson(e.payload)}
        </span>
      ),
    },
    { key: "hash", header: "Hash", render: (e) => <HashText value={e.hash} /> },
  ];

  return (
    <>
      <BentoGrid template="ledger">
        <Tile area="title" label="Witness Ledger">
          <TileLabel>Witness Ledger</TileLabel>
          <h1 className="display text-[1.75rem] md:text-display-lg">Flight recorder</h1>
          <p className="mt-2 max-w-prose text-umber">
            Every event carries a stamp copied from the one before. Edit any old event and the
            stamps stop matching.
          </p>
          <div className="mt-6 flex flex-wrap items-end gap-6">
            <StatTile label="Events" value={v?.checked ?? "—"} size="md" />
            <StatTile label="Checkpoints" value={v?.checkpoints.total ?? "—"} size="md" />
          </div>
          <div className="mt-4">{statusChip}</div>
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Hash chain">
          <Scene3D
            scene="chain"
            props={{ count: win.count, badIndex: win.badIndex, from: win.from }}
            label={
              v?.ok === false
                ? `Hash chain broken at seq ${v.first_bad_seq}`
                : "Hash chain, verified"
            }
            fallback={<ChainFallback count={win.count} badIndex={win.badIndex} />}
          />
          <div className="absolute bottom-4 left-4 right-4 flex flex-wrap items-center gap-2">
            {statusChip}
            {win.to > 0 && (
              <span className="rounded-full bg-paper-50/90 px-2.5 py-0.5 font-mono text-xs text-umber">
                showing #{win.from}–#{win.to}
              </span>
            )}
          </div>
        </Tile>

        <Tile area="card" label="Verify result">
          <TileLabel>Verify</TileLabel>
          {verify.error ? (
            <ErrorState error={verify.error} onRetry={() => verify.refetch()} />
          ) : !v ? (
            <LoadingTile className="h-24" />
          ) : (
            <div className="flex flex-col gap-3">
              {v.ok ? (
                <p>
                  All <strong>{v.checked}</strong> events recompute to their stored hashes, every
                  signature checks out, and the checkpoints match.
                </p>
              ) : (
                <div className="rounded-xl bg-ink p-3 text-paper">
                  <p className="font-medium">
                    {v.first_bad_seq
                      ? `First bad event: #${v.first_bad_seq}`
                      : "A checkpoint does not match"}
                  </p>
                  <p className="mt-1 text-sm text-paper/80">{v.reason ?? v.checkpoints.reason}</p>
                </div>
              )}
              <Button
                variant="secondary"

                loading={verify.isFetching}
                onClick={() => verify.refetch()}
              >
                Verify now
              </Button>
            </div>
          )}
        </Tile>

        <Tile area="text" label="Checkpoints and witness">
          <TileLabel>Checkpoints and witness</TileLabel>
          {v ? (
            <div className="flex flex-col gap-3 text-sm">
              <div className="flex flex-wrap gap-2">
                {v.checkpoints.ok ? (
                  <StatusChip tone="ok" label="Checkpoints match" />
                ) : (
                  <StatusChip tone="red" label="Checkpoint mismatch" />
                )}
                {v.checkpoints.witness_reachable === false ? (
                  <StatusChip tone="neutral" label="Witness unreachable" />
                ) : (
                  <StatusChip tone="info" label="Witness reachable" />
                )}
              </div>
              {v.checkpoints.reason && <p className="text-umber">{v.checkpoints.reason}</p>}
              {lastCp ? (
                <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-1">
                  <dt className="text-umber">Last range</dt>
                  <dd className="font-mono">
                    #{lastCp.from_seq}–#{lastCp.to_seq}
                  </dd>
                  <dt className="text-umber">Merkle root</dt>
                  <dd>
                    <HashText value={lastCp.merkle_root} label="Merkle root" />
                  </dd>
                  <dt className="text-umber">Witness copy</dt>
                  <dd>
                    {lastCp.witness_ack
                      ? `received ${formatIST(lastCp.sent_to_witness_at)}`
                      : "not sent yet"}
                  </dd>
                </dl>
              ) : (
                <EmptyState title="No checkpoints yet">
                  One is made every few minutes and sent to the outside witness.
                </EmptyState>
              )}
            </div>
          ) : (
            <LoadingTile className="h-28" />
          )}
        </Tile>

        <Tile area="cta" label="Actions">
          <div className="flex flex-col gap-3">
            {isAdmin && (
              <Button loading={createCp.isPending} onClick={() => createCp.mutate()} full>
                Checkpoint now
              </Button>
            )}
            {createCp.error ? <ErrorState error={createCp.error} /> : null}
            {isAdmin && health.data?.demo_mode && <TamperForm />}
            {!isAdmin && (
              <p className="text-sm text-umber">Checkpoints and the tamper demo are for HQ.</p>
            )}
          </div>
        </Tile>
      </BentoGrid>

      <WorkArea title="Legal holds">
        <p className="-mt-2 mb-3 max-w-prose text-sm text-umber">
          A red alert marks the packet, its scans, the alert and the CCTV footage around it as
          &ldquo;do not delete&rdquo;, so the evidence is still there when an inquiry starts.
        </p>
        {holds.error ? (
          <ErrorState error={holds.error} />
        ) : !holds.data ? (
          <LoadingTile className="h-24" />
        ) : (
          <DataTable
            caption="Legal holds"
            columns={holdColumns}
            rows={holds.data.slice(0, 12)}
            rowKey={(h) => h.id}
            empty={
              <EmptyState title="No legal holds">Holds appear when a red alert fires.</EmptyState>
            }
          />
        )}
        {holds.data && holds.data.length > 12 && (
          <p className="mt-3 text-xs text-umber">Showing the latest 12 of {holds.data.length}.</p>
        )}
      </WorkArea>

      <WorkArea
        title="Event timeline"
        actions={
          <>
            <input
              aria-label="Filter by event type"
              placeholder="Event type, e.g. auth.login"
              value={type}
              onChange={(e) => {
                setType(e.target.value.trim());
                setPages([undefined]);
              }}
              className="h-10 w-52 rounded-full border border-ink/20 bg-paper px-4 text-sm max-md:h-11 max-md:w-full"
            />
            <input
              aria-label="Filter by object id"
              placeholder="Object id"
              value={objectId}
              onChange={(e) => {
                setObjectId(e.target.value.trim());
                setPages([undefined]);
              }}
              className="h-10 w-40 rounded-full border border-ink/20 bg-paper px-4 font-mono text-sm max-md:h-11 max-md:w-full"
            />
          </>
        }
      >
        {events.error ? (
          <ErrorState error={events.error} onRetry={() => events.refetch()} />
        ) : !events.data ? (
          <LoadingTile className="h-48" />
        ) : (
          <>
            <DataTable
              caption="Ledger events, newest first"
              columns={columns}
              rows={events.data.events}
              rowKey={(e) => e.seq}
              rowClassName={(e) =>
                cn(
                  v?.first_bad_seq === e.seq &&
                    "bg-mist outline outline-2 -outline-offset-2 outline-ink",
                )
              }
              empty={<EmptyState title="No events match these filters" />}
            />
            <div className="mt-4 flex items-center justify-between gap-2">
              <Button
                variant="ghost"
                size="sm"

                disabled={pages.length <= 1}
                onClick={() => setPages((p) => p.slice(0, -1))}
              >
                ← Newer
              </Button>
              <span className="text-xs text-umber">Newest first · {PAGE} per page</span>
              <Button
                variant="ghost"
                size="sm"
                disabled={!events.data.next_seq}
                onClick={() => setPages((p) => [...p, events.data!.next_seq ?? undefined])}
              >
                Older →
              </Button>
            </div>
          </>
        )}
      </WorkArea>
    </>
  );
}
