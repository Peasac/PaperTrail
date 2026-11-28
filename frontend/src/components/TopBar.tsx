/** Demo clock and role badge for the top bar. Owner: P1. */
import { useEffect, useState } from "react";
import { Clock3 } from "lucide-react";
import { useClock } from "@/api/platform";
import type { User } from "@/api/client";
import { formatIST } from "@/lib/format";
import { ROLE_LABELS } from "@/lib/status";
import { cn } from "@/lib/cn";

/** Shows demo time in IST, ticking locally between polls, with the fast-forward offset. */
export function DemoClock({ className }: { className?: string }) {
  const clock = useClock();
  const [tick, setTick] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setTick(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);
  if (!clock.data) return null;
  const skew = new Date(clock.data.now).getTime() - clock.dataUpdatedAt;
  const now = new Date(tick + skew);
  const offset = clock.data.offset_minutes;
  return (
    <div
      className={cn("flex items-center gap-2 font-mono text-sm", className)}
      aria-label={`Demo time ${formatIST(now, true)}`}
    >
      <Clock3 aria-hidden className="size-4 text-umber" />
      <span>{formatIST(now, true)}</span>
      {offset !== 0 && (
        <span className="rounded-full bg-steel px-2 py-px text-xs text-ink">
          {offset > 0 ? "+" : ""}
          {Math.round(offset)} min
        </span>
      )}
    </div>
  );
}

export function RoleBadge({ user, className }: { user: User; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 rounded-full border border-ink/20 bg-paper-50 py-1 pl-1 pr-3 text-sm",
        className,
      )}
    >
      <span className="rounded-full bg-ink px-2 py-0.5 font-mono text-xs text-paper">
        {user.code}
      </span>
      <span>{ROLE_LABELS[user.role] ?? user.role}</span>
    </span>
  );
}
