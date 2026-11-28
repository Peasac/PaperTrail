/**
 * Alerts describe packets and events, never people (DESIGN.md section 9). Owner: P1.
 */
import type { ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import type { Alert } from "@/api/platform";
import { formatIST } from "@/lib/format";
import { cn } from "@/lib/cn";
import { CodeText } from "./Codes";
import { EmptyState } from "./States";
import { SeverityBadge } from "./StatusChip";

const KIND_LABELS: Record<string, string> = {
  missed_scan: "Missed scan",
  opening_not_scanned: "Opening not scanned",
  opened_early: "Opened early",
  wrong_place: "Wrong place",
  duplicate_qr: "Duplicate QR",
  unpacked_dispatch: "Left the press unsealed",
  vehicle_stopped: "Van stopped",
  off_route: "Off route",
  tracking_lost: "Tracking lost",
  single_official: "One official",
  invalid_signature: "Invalid signature",
  rough_sheet_mismatch: "Rough-sheet mismatch",
  leak_match: "Leak match",
};

export function AlertCard({
  alert,
  compact,
  action,
}: {
  alert: Alert;
  compact?: boolean;
  action?: ReactNode;
}) {
  return (
    <article
      className={cn(
        "rounded-xl border bg-paper-50 p-3",
        alert.severity === "red" ? "border-ink" : "border-umber/50",
        alert.acknowledged_by && "opacity-70",
      )}
    >
      <div className="flex flex-wrap items-center gap-2">
        <SeverityBadge severity={alert.severity} label={alert.severity_label} />
        <span className="text-sm font-medium">{KIND_LABELS[alert.kind] ?? alert.kind}</span>
        <span className="ml-auto font-mono text-xs text-umber">{formatIST(alert.created_at)}</span>
      </div>
      <p className={cn("mt-2 text-sm", compact && "line-clamp-2")}>{alert.message}</p>
      {(alert.packet_id || alert.user_code || alert.acknowledged_by) && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-umber">
          {alert.packet_id && <CodeText>{alert.packet_id}</CodeText>}
          {alert.user_code && <CodeText>{alert.user_code}</CodeText>}
          {alert.acknowledged_by && <span>Acknowledged by {alert.acknowledged_by}</span>}
        </div>
      )}
      {action && !alert.acknowledged_by && <div className="mt-2">{action}</div>}
    </article>
  );
}

export function AlertFeed({
  alerts,
  compact,
  max,
  renderAction,
}: {
  alerts: Alert[];
  compact?: boolean;
  max?: number;
  renderAction?: (a: Alert) => ReactNode;
}) {
  const shown = max ? alerts.slice(0, max) : alerts;
  if (shown.length === 0) {
    return <EmptyState title="No alerts">Every packet is where it should be.</EmptyState>;
  }
  return (
    <ul className="flex flex-col gap-2" aria-live="polite">
      <AnimatePresence initial={false}>
        {shown.map((a) => (
          <motion.li
            key={a.id}
            layout
            initial={{ opacity: 0, x: 12 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.25 }}
          >
            <AlertCard alert={a} compact={compact} action={renderAction?.(a)} />
          </motion.li>
        ))}
      </AnimatePresence>
    </ul>
  );
}
