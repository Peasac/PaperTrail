/** Big number with label and unit. `illustrative` adds the tag (CLAUDE.md rule 7). Owner: P1. */
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { IllustrativeTag } from "./IllustrativeTag";

interface StatTileProps {
  label: string;
  value: ReactNode;
  unit?: string;
  sub?: ReactNode;
  illustrative?: boolean;
  size?: "lg" | "md";
  className?: string;
}

export function StatTile({
  label,
  value,
  unit,
  sub,
  illustrative,
  size = "lg",
  className,
}: StatTileProps) {
  return (
    <div className={cn("min-w-0", className)}>
      <div className="flex items-center gap-2 text-micro font-medium uppercase tracking-[0.12em] text-umber">
        <span>{label}</span>
        {illustrative && <IllustrativeTag />}
      </div>
      <div
        className={cn(
          "display mt-1 flex items-baseline gap-2 break-words",
          size === "lg" ? "text-[2rem] md:text-display-lg" : "text-[1.5rem] md:text-display-md",
        )}
      >
        {/* numbers in DM Sans: Michroma draws 0 as a box, which misreads in a stat */}
        <span className="font-sans font-semibold normal-case tabular-nums tracking-[-0.02em]">
          {value}
        </span>
        {unit && (
          <span className="font-sans text-base normal-case tracking-normal text-umber">{unit}</span>
        )}
      </div>
      {sub && <div className="mt-1 text-sm text-umber">{sub}</div>}
    </div>
  );
}
