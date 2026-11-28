/**
 * Work-area table. On phones each row becomes a card of label/value pairs. Owner: P1.
 */
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { EmptyState } from "./States";

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  className?: string;
  /** hide this column in the phone card view */
  hideOnPhone?: boolean;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string | number;
  caption: string;
  empty?: ReactNode;
  rowClassName?: (row: T) => string | undefined;
  /** makes rows selectable (click or Enter) */
  onRowClick?: (row: T) => void;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  caption,
  empty,
  rowClassName,
  onRowClick,
}: DataTableProps<T>) {
  const clickable = (row: T) =>
    onRowClick
      ? {
          onClick: () => onRowClick(row),
          onKeyDown: (e: React.KeyboardEvent) => e.key === "Enter" && onRowClick(row),
          tabIndex: 0,
          role: "button" as const,
        }
      : {};
  if (rows.length === 0) return <>{empty ?? <EmptyState title="Nothing here yet" />}</>;
  return (
    <>
      {/* phones: cards */}
      <ul className="flex flex-col gap-2 md:hidden" aria-label={caption}>
        {rows.map((row) => (
          <li
            key={rowKey(row)}
            className={cn(
              "rounded-xl border border-ink/10 bg-paper p-3",
              onRowClick && "cursor-pointer",
              rowClassName?.(row),
            )}
            {...clickable(row)}
          >
            <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-1 text-sm">
              {columns
                .filter((c) => !c.hideOnPhone)
                .map((c) => (
                  <div key={c.key} className="contents">
                    <dt className="text-umber">{c.header}</dt>
                    <dd className="min-w-0 break-words">{c.render(row)}</dd>
                  </div>
                ))}
            </dl>
          </li>
        ))}
      </ul>
      {/* tablet and desktop: table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full border-collapse text-left text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="border-b border-ink/15 text-micro uppercase tracking-[0.12em] text-umber">
              {columns.map((c) => (
                <th key={c.key} scope="col" className={cn("px-3 py-2 font-medium", c.className)}>
                  {c.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={rowKey(row)}
                className={cn(
                  "border-b border-ink/5 align-top hover:bg-paper",
                  rowClassName?.(row),
                )}
              >
                {columns.map((c) => (
                  <td key={c.key} className={cn("px-3 py-2", c.className)}>
                    {c.render(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
