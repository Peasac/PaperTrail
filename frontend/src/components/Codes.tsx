/** Mono codes and shortened hashes with copy (DESIGN.md section 4). Owner: P1. */
import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { cn } from "@/lib/cn";
import { shortHash } from "@/lib/format";

export function CodeText({ children, className }: { children: string; className?: string }) {
  return (
    <span
      className={cn(
        "inline-block rounded-md bg-mist/80 px-1.5 py-px font-mono text-[0.85em] text-ink",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function HashText({
  value,
  chars = 4,
  className,
  label = "hash",
}: {
  value: string;
  chars?: number;
  className?: string;
  label?: string;
}) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1200);
    } catch {
      /* clipboard unavailable (http, permissions): the title still shows the full value */
    }
  };
  return (
    <span className={cn("inline-flex items-center gap-1 font-mono text-[0.85em]", className)}>
      <span title={value}>{shortHash(value, chars)}</span>
      <button
        type="button"
        onClick={copy}
        aria-label={copied ? `Copied ${label}` : `Copy ${label}`}
        className="rounded p-1 text-umber hover:bg-mist hover:text-ink"
      >
        {copied ? (
          <Check aria-hidden className="size-3.5" />
        ) : (
          <Copy aria-hidden className="size-3.5" />
        )}
      </button>
    </span>
  );
}
