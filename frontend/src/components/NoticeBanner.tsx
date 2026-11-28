/**
 * The attribution notice (CLAUDE.md rule 2). Required on every attribution view.
 * Not dismissible, and the text cannot be changed by callers. Owner: P1.
 */
import { ShieldAlert } from "lucide-react";
import { cn } from "@/lib/cn";

export const ATTRIBUTION_NOTICE =
  "Lead only. Acting on a person needs a second, independent piece of evidence.";

export function NoticeBanner({ className }: { className?: string }) {
  return (
    <div
      role="note"
      className={cn(
        "flex items-start gap-2 rounded-xl border border-ink bg-paper px-3 py-2 text-sm font-medium text-ink",
        className,
      )}
    >
      <ShieldAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
      <span>{ATTRIBUTION_NOTICE}</span>
    </div>
  );
}
