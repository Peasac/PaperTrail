/**
 * Press packing station. Owner: P1. Template: ledger.
 * Every booklet QR is scanned into its envelope; wrong, repeated or forged booklets are
 * refused on the spot, and the envelope seals only when every planned booklet is in.
 * A USB barcode scanner types into the scan field and presses Enter.
 * Data: GET /press/envelopes, GET /press/envelopes/{id}, POST .../pack, .../demo-scan,
 * .../seal, POST /press/reserve.
 */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError } from "@/api/client";
import { useHealth } from "@/api/platform";
import {
  usePack,
  usePressEnvelopes,
  usePrintReserve,
  useSeal,
  useStation,
  type DemoKind,
  type PackOut,
  type PackScanRow,
} from "@/api/press";
import { useAuth } from "@/auth/AuthProvider";
import { BentoGrid, Tile, TileLabel, WorkArea } from "@/components/Bento";
import { Button } from "@/components/Button";
import { DataTable, type Column } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingTile } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { StatTile } from "@/components/StatTile";
import { StatusChip } from "@/components/StatusChip";
import { cn } from "@/lib/cn";
import { formatIST } from "@/lib/format";

const DEMO: { kind: DemoKind; label: string }[] = [
  { kind: "next", label: "Next booklet" },
  { kind: "other", label: "Booklet from another envelope" },
  { kind: "again", label: "Same booklet again" },
  { kind: "forged", label: "Forged QR" },
  { kind: "rest", label: "Scan all the rest" },
];

function errorText(e: unknown): string | null {
  if (!e) return null;
  return e instanceof ApiError || e instanceof Error ? e.message : "Something went wrong";
}

/** Still fallback: one slot per planned booklet. */
function PackGrid({ packed, planned }: { packed: number; planned: number }) {
  return (
    <div className="grid h-full grid-cols-6 content-center gap-1.5 p-6 md:grid-cols-10">
      {Array.from({ length: planned }, (_, i) => (
        <div
          key={i}
          className={cn(
            "flex min-h-9 items-center justify-center rounded-md border text-[10px]",
            i < packed
              ? "border-moss bg-moss text-paper"
              : "border-dashed border-umber/40 text-umber",
          )}
        >
          {i < packed ? "in" : i + 1}
        </div>
      ))}
    </div>
  );
}

export default function PressPage() {
  const { user } = useAuth();
  const canPack = user?.role === "printer" || user?.role === "admin";
  const demoMode = useHealth().data?.demo_mode;
  const envelopes = usePressEnvelopes();
  const [picked, setPicked] = useState<string | null>(null);
  const list = envelopes.data ?? [];
  const current = picked ?? list[0]?.envelope_id ?? null;
  const station = useStation(current);
  const pack = usePack(current);
  const seal = useSeal(current);
  const reserve = usePrintReserve();
  const [qr, setQr] = useState("");
  const [last, setLast] = useState<PackOut | null>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => setLast(null), [current]);

  const st = station.data;
  const sealedCount = list.filter((e) => e.sealed).length;
  const complete = !!st && st.planned > 0 && st.packed === st.planned;

  const onScan = (e: FormEvent) => {
    e.preventDefault();
    if (!qr.trim()) return;
    pack.mutate({ qr: qr.trim() }, { onSuccess: setLast, onSettled: () => setQr("") });
    input.current?.focus();
  };

  const columns: Column<PackScanRow>[] = [
    { key: "at", header: "Time", render: (r) => formatIST(r.at, true) },
    {
      key: "booklet",
      header: "Booklet",
      render: (r) => <span className="font-mono">{r.booklet_id ?? "—"}</span>,
    },
    {
      key: "result",
      header: "Result",
      render: (r) => <StatusChip tone={r.ok ? "ok" : "red"} label={r.result_label} />,
    },
  ];

  return (
    <>
      <BentoGrid template="ledger">
        <Tile area="title" label="Press packing">
          <TileLabel>Press packing station</TileLabel>
          <h1 className="display text-display-lg">Every booklet in, then the seal</h1>
          <p className="mt-2 max-w-prose text-umber">
            Each booklet&apos;s QR is scanned into its envelope. A booklet meant for another
            envelope, one already packed or a forged QR is refused on the spot. The envelope can be
            sealed only when every planned booklet is in. An envelope that leaves unsealed raises an
            alert at its first scan on the road.
          </p>
          <div className="mt-5 grid grid-cols-2 gap-4">
            <StatTile
              size="md"
              label="Envelopes sealed"
              value={envelopes.data ? `${sealedCount}/${list.length}` : "—"}
              sub="at the press"
            />
            <StatTile
              size="md"
              label={current ?? "Envelope"}
              value={st ? `${st.packed}/${st.planned}` : "—"}
              sub={st?.sealed ? "sealed" : "booklets packed"}
            />
          </div>
        </Tile>

        <Tile area="hero" variant="mist" bleed label="Envelope contents">
          {st ? (
            <>
              <Scene3D
                scene="press"
                props={{
                  packed: st.packed,
                  planned: st.planned,
                  sealed: st.sealed,
                  refused: !!last && !last.scan.ok,
                  code: st.envelope_id,
                }}
                label={`${st.envelope_id}: ${st.packed} of ${st.planned} booklets packed${st.sealed ? ", sealed" : ""}`}
                fallback={<PackGrid packed={st.packed} planned={st.planned} />}
              />
              <div className="absolute left-4 right-4 top-4 flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-paper-50/90 px-2.5 py-1 font-mono text-sm">
                  {st.envelope_id}
                </span>
                <StatusChip
                  tone={st.sealed ? "ok" : complete ? "info" : "amber"}
                  size="md"
                  label={
                    st.sealed
                      ? `Sealed ${formatIST(st.packed_at)}`
                      : complete
                        ? "Complete: ready to seal"
                        : `${st.planned - st.packed} booklets to go`
                  }
                />
              </div>
              {last && (
                <p
                  className={cn(
                    "absolute bottom-4 left-4 right-4 rounded-xl px-3 py-2 text-sm shadow-tile",
                    last.scan.ok ? "bg-paper-50" : "bg-ink text-paper",
                  )}
                  role="status"
                >
                  {last.scan.ok ? "✓ " : "✕ "}
                  {last.message}
                </p>
              )}
            </>
          ) : current ? (
            <LoadingTile className="h-full" />
          ) : (
            <EmptyState title="No printed envelopes yet" />
          )}
        </Tile>

        <Tile area="card" label="Envelopes">
          <TileLabel>Envelope</TileLabel>
          {envelopes.error ? (
            <ErrorState error={envelopes.error} onRetry={() => envelopes.refetch()} />
          ) : (
            <label className="block text-sm">
              <span className="sr-only">Envelope</span>
              <select
                value={current ?? ""}
                onChange={(e) => setPicked(e.target.value)}
                className="h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-3"
              >
                {list.map((e) => (
                  <option key={e.envelope_id} value={e.envelope_id}>
                    {e.envelope_id}: {e.sealed ? "sealed" : `${e.packed}/${e.planned} packed`}
                  </option>
                ))}
              </select>
            </label>
          )}
          {canPack && (
            <div className="mt-3">
              <Button
                size="sm"
                variant="secondary"
                loading={reserve.isPending}
                onClick={() =>
                  reserve.mutate(undefined, { onSuccess: (s) => setPicked(s.envelope_id) })
                }
              >
                Print a reserve envelope
              </Button>
              <p className="mt-1 text-xs text-umber">
                30 spare booklets for the story centre, held at the press.
              </p>
              {errorText(reserve.error) && (
                <p className="mt-1 text-xs text-umber">{errorText(reserve.error)}</p>
              )}
            </div>
          )}
        </Tile>

        <Tile area="text" label="Scan">
          <TileLabel>Scan a booklet</TileLabel>
          {canPack && st && !st.sealed ? (
            <>
              <form onSubmit={onScan} className="flex gap-2">
                <label className="flex-1 text-sm">
                  <span className="sr-only">Booklet QR</span>
                  <input
                    ref={input}
                    value={qr}
                    onChange={(e) => setQr(e.target.value)}
                    placeholder="Scan or paste the booklet QR"
                    autoComplete="off"
                    className="h-11 w-full rounded-lg border border-ink/20 bg-paper-50 px-3 font-mono text-sm"
                  />
                </label>
                <Button type="submit" loading={pack.isPending && !!qr}>
                  Pack
                </Button>
              </form>
              {demoMode && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {DEMO.map((d) => (
                    <Button
                      key={d.kind}
                      size="sm"
                      variant="ghost"
                      disabled={pack.isPending}
                      onClick={() => pack.mutate({ demo: d.kind }, { onSuccess: setLast })}
                    >
                      {d.label}
                    </Button>
                  ))}
                </div>
              )}
              {errorText(pack.error) && (
                <p className="mt-2 text-sm text-umber">{errorText(pack.error)}</p>
              )}
            </>
          ) : (
            <EmptyState
              title={
                st?.sealed
                  ? "Sealed: nothing more goes in"
                  : canPack
                    ? "Pick an envelope"
                    : "Only the press packs envelopes"
              }
            />
          )}
        </Tile>

        <Tile area="cta" variant="dark" stickyMobile label="Seal">
          {st?.sealed ? (
            <p className="text-sm text-paper/90">
              {st.envelope_id} is sealed with all {st.planned} booklets inside. The seal is in the
              ledger.
            </p>
          ) : canPack && st ? (
            <div className="flex flex-col gap-2">
              <Button
                variant="secondary"
                size="lg"
                full
                disabled={!complete}
                loading={seal.isPending}
                onClick={() => seal.mutate()}
              >
                {complete ? `Seal ${st.envelope_id}` : `Seal (${st.planned - st.packed} missing)`}
              </Button>
              {errorText(seal.error) && (
                <p className="text-sm text-paper">{errorText(seal.error)}</p>
              )}
            </div>
          ) : (
            <p className="text-sm text-paper/90">The printer seals each envelope.</p>
          )}
        </Tile>
      </BentoGrid>

      <WorkArea title="Scans at this envelope">
        {st ? (
          <DataTable
            columns={columns}
            rows={st.recent}
            rowKey={(r) => r.id}
            caption={`Latest scans for ${st.envelope_id}`}
            empty="No scans yet"
          />
        ) : (
          <LoadingTile className="h-32" />
        )}
      </WorkArea>
    </>
  );
}
