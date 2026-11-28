/**
 * The attribution notice (CLAUDE.md rule 2). Required on every attribution view.
 * Not dismissible, and the text cannot be changed by callers. Owner: P1.
 */
import { cn } from "@/lib/cn";

export const ATTRIBUTION_NOTICE =
  "Lead only. Acting on a person needs a second, independent piece of evidence.";

export function NoticeBanner({ className }: { className?: string }) {
  return (
    <div
      role="note"
      className={cn(
        "border-l-4 border-ink bg-paper py-2 pl-3 pr-3 text-sm font-medium text-ink",
        className,
      )}
    >
      {ATTRIBUTION_NOTICE}
    </div>
  );
}
