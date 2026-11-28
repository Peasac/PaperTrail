/** Loading, empty and error states. Owner: P1. */
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Button } from "./Button";

export function LoadingTile({
  label = "Loading",
  className,
}: {
  label?: string;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("animate-pulse rounded-tile bg-mist/60", className)}
    >
      <span className="sr-only">{label}</span>
    </div>
  );
}

export function EmptyState({
  title,
  children,
  className,
}: {
  title: string;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("border-l-2 border-mist py-1 pl-3 text-umber", className)}>
      <div className="font-medium text-ink">{title}</div>
      {children && <div className="text-sm">{children}</div>}
    </div>
  );
}

export function ErrorState({
  error,
  onRetry,
  className,
}: {
  error: unknown;
  onRetry?: () => void;
  className?: string;
}) {
  const message = error instanceof Error ? error.message : "Something went wrong";
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-wrap items-center gap-3 border-l-4 border-umber bg-paper py-2 pl-3 pr-2 text-sm text-umber",
        className,
      )}
    >
      <span className="min-w-0 flex-1">
        <span className="font-medium text-ink">Could not load. </span>
        {message}
      </span>
      {onRetry && (
        <Button size="sm" variant="ghost" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}
