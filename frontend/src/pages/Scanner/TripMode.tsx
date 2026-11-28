/**
 * Trip mode for drivers: while on, the phone reports its position every 20 s for the
 * packets in the van (open trips start when the driver scans a packet out). The screen
 * is kept awake; fixes are buffered while offline and sent when the signal returns.
 */
import { useEffect, useRef, useState } from "react";
import { useSendPings, useTrips, type FixIn } from "@/api/seals";
import { Button } from "@/components/Button";
import { StatusChip } from "@/components/StatusChip";
import { formatIST } from "@/lib/format";

const EVERY_MS = 20_000;
const MAX_BUFFER = 300;

interface Props {
  fix: { lat: number; lng: number; accuracy: number } | null;
}

type WakeLock = { release: () => Promise<void> };

export function TripMode({ fix }: Props) {
  const trips = useTrips();
  const send = useSendPings();
  const active = (trips.data ?? []).filter((t) => t.status === "active");
  const [on, setOn] = useState(false);
  const [inVan, setInVan] = useState<Set<string> | null>(null);
  const [lastSent, setLastSent] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(0);
  const [awake, setAwake] = useState(false);
  const buffer = useRef<FixIn[]>([]);
  const fixRef = useRef(fix);
  fixRef.current = fix;
  const chosen = inVan ?? new Set(active.map((t) => t.packet_id));
  const chosenRef = useRef(chosen);
  chosenRef.current = chosen;

  useEffect(() => {
    if (!on) return;
    let lock: WakeLock | null = null;
    const nav = navigator as Navigator & {
      wakeLock?: { request: (t: "screen") => Promise<WakeLock> };
    };
    nav.wakeLock
      ?.request("screen")
      .then((l) => {
        lock = l;
        setAwake(true);
      })
      .catch(() => setAwake(false));
    const tick = () => {
      const f = fixRef.current;
      if (f) {
        buffer.current.push({
          lat: f.lat,
          lng: f.lng,
          accuracy_m: f.accuracy,
          at: new Date().toISOString(),
        });
        buffer.current = buffer.current.slice(-MAX_BUFFER);
      }
      if (!buffer.current.length || !navigator.onLine) {
        setWaiting(buffer.current.length);
        return;
      }
      const batch = buffer.current;
      buffer.current = [];
      send.mutate(
        { fixes: batch, packet_ids: [...chosenRef.current] },
        {
          onSuccess: () => setLastSent(new Date().toISOString()),
          onError: () => {
            buffer.current = [...batch, ...buffer.current].slice(-MAX_BUFFER);
          },
          onSettled: () => setWaiting(buffer.current.length),
        },
      );
    };
    tick();
    const id = window.setInterval(tick, EVERY_MS);
    return () => {
      window.clearInterval(id);
      void lock?.release();
      setAwake(false);
    };
    // send.mutate is stable enough for this interval; refs carry the latest values
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [on]);

  if (!active.length) {
    return (
      <p className="text-sm text-umber">
        No open trip. A trip opens when you scan a packet out at a checkpoint (for example
        &ldquo;Leave warehouse&rdquo;).
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <ul className="flex flex-col gap-2">
        {active.map((t) => (
          <li key={t.id} className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={chosen.has(t.packet_id)}
              disabled={on}
              aria-label={`${t.packet_id} is in the van`}
              onChange={(e) => {
                const n = new Set(chosen);
                if (e.target.checked) n.add(t.packet_id);
                else n.delete(t.packet_id);
                setInVan(n);
              }}
            />
            <span className="whitespace-nowrap font-mono">{t.packet_id}</span>
            <span className="text-umber">to {t.to_site}</span>
            <StatusChip
              className="ml-auto"
              tone={["stopped", "off_route", "silent"].includes(t.state) ? "amber" : "info"}
              label={t.state_label}
            />
          </li>
        ))}
      </ul>
      <Button
        size="lg"
        full
        variant={on ? "secondary" : "primary"}
        disabled={!on && (!fix || chosen.size === 0)}
        onClick={() => setOn((v) => !v)}
      >
        {on ? "Stop trip mode" : "Start trip mode"}
      </Button>
      <p className="text-xs text-umber" aria-live="polite">
        {on
          ? `Reporting every 20 s${awake ? ", screen kept awake" : " (keep this screen open)"}.`
          : "Turn on before you drive. Keep this page open."}
        {lastSent && ` Last sent ${formatIST(lastSent, true)}.`}
        {waiting > 0 && ` ${waiting} positions waiting for signal.`}
      </p>
      {send.error && <p className="text-xs text-umber">{(send.error as Error).message}</p>}
    </div>
  );
}
