/**
 * Status = colour + shape + words (CLAUDE.md rule 8, DESIGN.md section 3). Owner: P1.
 * Pass the API's *_label text as `label`; pick the tone with the maps in lib/status.ts.
 * The shape mark (dot, ring, dashed ring, triangle, square, diamond) is the second
 * signal after the words, so the chip still reads in greyscale.
 */
import { cn } from "@/lib/cn";
import type { Tone } from "@/lib/status";

const STYLES: Record<Tone, string> = {
  ok: "bg-moss text-ink border-moss",
  info: "bg-steel text-ink border-steel",
  neutral: "bg-mist text-umber border-mist",
  amber: "bg-paper text-umber border-umber border-2",
  red: "bg-ink text-paper border-ink",
  lead: "bg-paper text-ink border-ink",
};

export function StatusMark({ tone, className }: { tone: Tone; className?: string }) {
  return <span aria-hidden className={cn("mark", `mark-${tone}`, className)} />;
}

interface StatusChipProps {
  tone: Tone;
  label: string;
  size?: "sm" | "md";
  className?: string;
}

export function StatusChip({ tone, label, size = "sm", className }: StatusChipProps) {
  return (
    <span
      data-tone={tone}
      className={cn(
        "inline-flex max-w-full items-center gap-2 rounded-full border font-medium",
        size === "sm" ? "px-2.5 py-0.5 text-[13px]" : "px-3 py-1 text-sm",
        STYLES[tone],
        className,
      )}
    >
      <StatusMark tone={tone} />
      <span className="truncate">{label}</span>
    </span>
  );
}

export function SeverityBadge({ severity, label }: { severity: "amber" | "red"; label: string }) {
  return <StatusChip tone={severity} label={label} />;
}
