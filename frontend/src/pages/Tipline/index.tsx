/**
 * Public tipline (guide module 10). Owner: P3. No login. JPEG, PNG or PDF up to 10 MB;
 * the server checks the content type, the size and a per-address hourly limit.
 */
import { useRef, useState, type FormEvent } from "react";
import { motion } from "framer-motion";
import { ApiError } from "@/api/client";
import { useSubmitTip } from "@/api/radar";
import { Button } from "@/components/Button";

export default function TiplinePage() {
  const submit = useSubmitTip();
  const [file, setFile] = useState<File | null>(null);
  const [note, setNote] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const err =
    submit.error instanceof ApiError
      ? submit.error.message
      : submit.error
        ? "Something went wrong"
        : null;

  const send = (e: FormEvent) => {
    e.preventDefault();
    if (file) submit.mutate({ file, note: note.trim() || undefined });
  };

  return (
    <main className="min-h-dvh bg-paper px-4 py-10 text-ink md:py-16">
      <div className="mx-auto max-w-xl">
        <p className="text-micro uppercase tracking-[0.14em] text-umber">PaperTrail · Tipline</p>
        <h1 className="display mt-2 text-[1.8rem] md:text-display-lg">Seen a leaked paper?</h1>
        <p className="mt-3 text-umber">
          Send a photo or PDF of what you saw. You do not need to give your name. We only keep what
          is needed to check it.
        </p>
        {submit.data ? (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-8 rounded-tile border border-moss bg-paper-50 p-6 shadow-tile"
          >
            <p className="text-lg font-medium">{submit.data.message}</p>
            <p className="mt-2 text-umber">
              Receipt <span className="font-mono text-ink">{submit.data.receipt_id}</span>. Keep it
              if you want to refer to this tip.
            </p>
          </motion.div>
        ) : (
          <form
            onSubmit={send}
            className="mt-8 flex flex-col gap-4 rounded-tile border border-ink/10 bg-paper-50 p-5 shadow-tile md:p-6"
          >
            <input
              ref={input}
              type="file"
              accept="image/jpeg,image/png,application/pdf"
              className="sr-only"
              id="tipfile"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
            <label
              htmlFor="tipfile"
              className="flex min-h-28 cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-ink/20 p-4 text-center hover:border-ink/50"
            >
              <span className="font-medium">{file ? file.name : "Choose a photo or PDF"}</span>
              <span className="mt-1 text-xs text-umber">
                {file
                  ? `${(file.size / 1024 / 1024).toFixed(1)} MB`
                  : "JPEG, PNG or PDF, up to 10 MB"}
              </span>
            </label>
            <label className="text-sm">
              Where did you see it? (optional)
              <textarea
                value={note}
                maxLength={1000}
                onChange={(e) => setNote(e.target.value)}
                rows={3}
                className="mt-1 w-full rounded-xl border border-ink/20 bg-paper p-3"
              />
            </label>
            <Button type="submit" size="lg" disabled={!file} loading={submit.isPending}>
              Send tip
            </Button>
            {err && (
              <p role="alert" className="text-sm font-medium">
                {err}
              </p>
            )}
          </form>
        )}
      </div>
    </main>
  );
}
