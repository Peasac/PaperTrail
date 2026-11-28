/**
 * Status = colour + icon + words (CLAUDE.md rule 8, DESIGN.md section 3). Owner: P1.
 * Pass the API's *_label text as `label`; pick the tone with the maps in lib/status.ts.
 */
import type { ComponentType } from "react";
import {
  CircleCheck,
  CircleDashed,
  Info,
  OctagonAlert,
  Search,
  TriangleAlert,
  type LucideProps,
} from "lucide-react";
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

const ICONS: Record<Tone, ComponentType<LucideProps>> = {
  ok: CircleCheck,
  info: Info,
  neutral: CircleDashed,
  amber: TriangleAlert,
  red: OctagonAlert,
  lead: Search,
};

interface StatusChipProps {
  tone: Tone;
  label: string;
  icon?: ComponentType<LucideProps>;
  size?: "sm" | "md";
  className?: string;
}

export function StatusChip({ tone, label, icon, size = "sm", className }: StatusChipProps) {
  const Icon = icon ?? ICONS[tone];
  return (
    <span
      data-tone={tone}
      className={cn(
        "inline-flex max-w-full items-center gap-1.5 rounded-full border font-medium",
        size === "sm" ? "px-2.5 py-0.5 text-[13px]" : "px-3 py-1 text-sm",
        STYLES[tone],
        className,
      )}
    >
      <Icon aria-hidden className={size === "sm" ? "size-3.5 shrink-0" : "size-4 shrink-0"} />
      <span className="truncate">{label}</span>
    </span>
  );
}

export function SeverityBadge({ severity, label }: { severity: "amber" | "red"; label: string }) {
  return <StatusChip tone={severity} label={label} />;
}
