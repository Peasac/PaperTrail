/**
 * Phone scanner (/scan), own shell, no 3D. Owner: P1.
 * Camera QR (html5-qrcode), GPS with accuracy, seal photo, offline queue.
 * Phone browsers allow camera and GPS only on HTTPS (use the tunnel URL).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/auth/AuthProvider";
import { ApiError } from "@/api/client";
import { useSubmitScan, type ScanOut } from "@/api/seals";
import { Button } from "@/components/Button";
import { ErrorState } from "@/components/States";
import { StatusChip } from "@/components/StatusChip";
import { deviceId, enqueue, queuedToInput, readQueue, removeQueued } from "@/lib/scanQueue";
import { ROLE_LABELS } from "@/lib/status";
import { cn } from "@/lib/cn";
import { TripMode } from "./TripMode";

interface Fix {
  lat: number;
  lng: number;
  accuracy: number;
}

function useGeolocation() {
  const [fix, setFix] = useState<Fix | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!("geolocation" in navigator)) {
      setError("This browser cannot share location.");
      return;
    }
    const id = navigator.geolocation.watchPosition(
      (p) => {
        setFix({ lat: p.coords.latitude, lng: p.coords.longitude, accuracy: p.coords.accuracy });
        setError(null);
      },
      (e) =>
        setError(
          e.code === e.PERMISSION_DENIED
            ? "Location permission was refused. Allow it in the browser settings."
            : "Waiting for a location fix…",
        ),
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 20000 },
    );
    return () => navigator.geolocation.clearWatch(id);
  }, []);
  return { fix, error };
}

function useOnline() {
  const [online, setOnline] = useState(() => navigator.onLine);
  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);
  return online;
}

function Camera({ onRead }: { onRead: (text: string) => void }) {
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scanner = useRef<{ stop: () => Promise<void>; clear: () => void } | null>(null);

  const stop = useCallback(async () => {
    try {
      await scanner.current?.stop();
      scanner.current?.clear();
    } catch {
      /* already stopped */
    }
    scanner.current = null;
    setRunning(false);
  }, []);

  const start = async () => {
    setError(null);
    try {
      const { Html5Qrcode } = await import("html5-qrcode");
      const s = new Html5Qrcode("qr-reader", { verbose: false });
      scanner.current = s;
      await s.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 240, height: 240 } },
        (text) => {
          onRead(text);
          void stop();
        },
        () => undefined,
      );
      setRunning(true);
    } catch (e) {
      setError(
        window.isSecureContext
          ? "Could not open the camera. Check the camera permission."
          : "The camera needs an HTTPS address. Open this page through the tunnel URL.",
      );
      scanner.current = null;
      void e;
    }
  };

  useEffect(() => () => void stop(), [stop]);

  return (
    <div className="flex flex-col gap-2">
      <div
        id="qr-reader"
        className={cn("overflow-hidden rounded-tile bg-ink", running ? "min-h-[260px]" : "hidden")}
      />
      {running ? (
        <Button variant="secondary" onClick={() => void stop()} full>
          Stop camera
        </Button>
      ) : (
        <Button size="lg" onClick={() => void start()} full>
          Scan seal with camera
        </Button>
      )}
      {error && <p className="text-sm text-umber">{error}</p>}
    </div>
  );
}

function Result({ out }: { out: ScanOut }) {
  return (
    <div className="flex flex-col gap-2 rounded-tile border border-ink/15 bg-paper-50 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="display text-lg">{out.packet_id ?? "Unknown seal"}</span>
        {out.sig_valid ? (
          <StatusChip tone="ok" label="Seal signature valid" />
        ) : (
          <StatusChip tone="red" label="Signature check failed" />
        )}
        {out.late_sync && <StatusChip tone="amber" label="Late sync" />}
        {out.device_time_trusted === false && (
          <StatusChip tone="amber" label="Device time not trusted: receive time used" />
        )}
      </div>
      <p className="text-sm">
        {out.checkpoint_name
          ? `Recorded: ${out.checkpoint_name}.`
          : out.sig_valid
            ? "This packet's route is already complete."
            : "Not recorded against any packet."}
      </p>
      {out.alerts_raised.map((a) => (
        <div
          key={a.id}
          className={cn(
            "border-l-4 py-1 pl-3 text-sm",
            a.severity === "red" ? "border-ink" : "border-umber",
          )}
        >
          <span className="font-medium">{a.severity_label}. </span>
          {a.message}
        </div>
      ))}
    </div>
  );
}

export default function ScannerPage() {
  const { user } = useAuth();
  const { fix, error: geoError } = useGeolocation();
  const online = useOnline();
  const submit = useSubmitScan();
  const [payload, setPayload] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [result, setResult] = useState<ScanOut | null>(null);
  const [queued, setQueued] = useState(() => readQueue().length);
  const [syncing, setSyncing] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [photoKey, setPhotoKey] = useState(0); // remounts the file input to clear it

  useEffect(() => {
    if (!photo) return setPreview(null);
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  // one sync at a time: without this, a re-render while syncing started a second pass
  // that sent the same queued scans again
  const syncingRef = useRef(false);
  const send1 = submit.mutateAsync;
  const sync = useCallback(async () => {
    if (syncingRef.current) return;
    const q = readQueue();
    if (!q.length || !navigator.onLine) return;
    syncingRef.current = true;
    setSyncing(true);
    let sent = 0;
    try {
      for (const item of q) {
        // oldest first, one by one
        try {
          const out = await send1(await queuedToInput(item));
          removeQueued(item);
          sent += 1;
          setResult(out);
        } catch (e) {
          if (!(e instanceof ApiError)) break; // still offline
          removeQueued(item); // rejected by the server: do not retry forever
        }
      }
    } finally {
      syncingRef.current = false;
      setQueued(readQueue().length);
      setSyncing(false);
    }
    if (sent) setNotice(`${sent} queued scan${sent === 1 ? "" : "s"} sent.`);
  }, [send1]);

  useEffect(() => {
    if (online) void sync();
  }, [online, sync]);

  const send = async () => {
    if (!fix || !payload.trim()) return;
    setNotice(null);
    setResult(null);
    const input = {
      qr_payload: payload.trim(),
      lat: fix.lat,
      lng: fix.lng,
      accuracy_m: fix.accuracy,
      device_time: new Date().toISOString(),
      device_id: deviceId(),
      photo,
    };
    const keep = async () => {
      const item = await enqueue(input);
      setQueued(readQueue().length);
      setNotice(
        `No connection: scan saved on this phone and will be sent automatically.${
          item.photoDropped ? " The photo was too large to keep offline." : ""
        }`,
      );
    };
    if (!navigator.onLine) return keep();
    try {
      setResult(await submit.mutateAsync(input));
      setPayload("");
      setPhoto(null);
      setPhotoKey((k) => k + 1);
    } catch (e) {
      if (e instanceof ApiError) return; // shown below
      await keep();
    }
  };

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-4 p-4 pb-10">
      <header className="flex items-center justify-between">
        <span className="display text-[15px]">Scanner</span>
        <span className="text-right text-xs text-umber">
          {user ? `${user.code} · ${ROLE_LABELS[user.role]}` : ""}
          <br />
          <span className={cn("font-medium", online ? "text-ink" : "text-umber")}>
            {online ? "Online" : "Offline"}
          </span>
          {queued > 0 && ` · ${queued} waiting to sync`}
        </span>
      </header>

      <section className="flex flex-col gap-3 rounded-tile border border-ink/10 bg-paper-50 p-4">
        <h1 className="text-micro font-medium uppercase tracking-[0.12em] text-umber">
          1. Read the seal
        </h1>
        <Camera onRead={(t) => setPayload(t)} />
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-umber">or type / paste the code under the QR</span>
          <textarea
            value={payload}
            onChange={(e) => setPayload(e.target.value)}
            rows={2}
            spellCheck={false}
            className="rounded-xl border border-ink/20 bg-paper p-2 font-mono text-xs"
            aria-label="Seal code"
          />
        </label>
      </section>

      <section className="flex flex-col gap-3 rounded-tile border border-ink/10 bg-paper-50 p-4">
        <h2 className="text-micro font-medium uppercase tracking-[0.12em] text-umber">
          2. Location and photo
        </h2>
        <p className="text-sm" aria-live="polite">
          {fix ? (
            <>
              Location fixed, <span className="font-mono">±{Math.round(fix.accuracy)} m</span>
            </>
          ) : (
            <span className="text-umber">{geoError ?? "Getting location…"}</span>
          )}
        </p>
        <label className="flex flex-col gap-2 text-sm">
          <span>Photo of the seal (optional)</span>
          <input
            key={photoKey}
            type="file"
            accept="image/*"
            capture="environment"
            onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
            className="text-sm file:mr-3 file:rounded-full file:border file:border-ink/25 file:bg-paper file:px-3 file:py-2"
          />
        </label>
        {preview && (
          <img
            src={preview}
            alt="Seal photo preview"
            className="max-h-40 rounded-xl object-cover"
          />
        )}
      </section>

      <Button
        size="lg"
        full
        disabled={!fix || !payload.trim()}
        loading={submit.isPending || syncing}
        onClick={() => void send()}
      >
        Record scan
      </Button>
      {!fix && (
        <p className="-mt-2 text-center text-xs text-umber">
          A location fix is needed before recording.
        </p>
      )}

      {submit.error instanceof ApiError ? <ErrorState error={submit.error} /> : null}
      {notice && <p className="border-l-4 border-steel py-1 pl-3 text-sm">{notice}</p>}
      {result && <Result out={result} />}

      {user?.role === "controller" && (
        <section className="flex flex-col gap-3 rounded-tile border border-ink/10 bg-paper-50 p-4">
          <h2 className="text-micro font-medium uppercase tracking-[0.12em] text-umber">
            Trip mode
          </h2>
          <TripMode fix={fix} />
        </section>
      )}

      <Link to="/" className="mt-auto text-center text-sm text-umber underline underline-offset-4">
        Leave scanner
      </Link>
    </main>
  );
}
