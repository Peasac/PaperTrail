/**
 * The bento format (DESIGN.md section 2). Owner: P1.
 *
 *   <BentoGrid template="hub">
 *     <Tile area="title">…</Tile>
 *     <Tile area="hero" variant="mist">…</Tile>
 *   </BentoGrid>
 *   <WorkArea title="Events">…</WorkArea>
 *
 * Phones get one column in reading order; md-lg six columns; xl twelve.
 * Override the templates per page with `areas={{ md, xl }}` (CSS grid-template-areas strings).
 */
import type { CSSProperties, ReactNode } from "react";
import { motion } from "framer-motion";
import { cn } from "@/lib/cn";

export type TileArea = "title" | "hero" | "card" | "text" | "media" | "body" | "cta";

/** Named layouts (DESIGN.md section 2): pick the one that fits the screen's job. */
export type BentoTemplate = "hub" | "atlas" | "ledger" | "poster";

interface BentoGridProps {
  children: ReactNode;
  template?: BentoTemplate;
  className?: string;
  areas?: { base?: string; md?: string; xl?: string };
}

export function BentoGrid({ children, template = "hub", className, areas }: BentoGridProps) {
  const style = {
    ...(areas?.base ? { "--bento-base": areas.base } : {}),
    ...(areas?.md ? { "--bento-md": areas.md } : {}),
    ...(areas?.xl ? { "--bento-xl": areas.xl } : {}),
  } as CSSProperties;
  return (
    <div className={cn("bento", className)} data-template={template} style={style}>
      {children}
    </div>
  );
}

const ORDER: Record<TileArea, number> = {
  title: 0,
  hero: 1,
  card: 2,
  text: 3,
  media: 4,
  body: 5,
  cta: 6,
};

const VARIANTS = {
  surface: "bg-paper-50 border border-ink/10 shadow-tile",
  mist: "bg-mist/70 border border-ink/10",
  dark: "bg-ink text-paper border border-ink",
  plain: "bg-transparent",
} as const;

interface TileProps {
  area: TileArea;
  children: ReactNode;
  variant?: keyof typeof VARIANTS;
  className?: string;
  /** accessible name for the region */
  label?: string;
  /** phones: pin this tile to the bottom of the screen (primary action) */
  stickyMobile?: boolean;
  /** no inner padding (hero visuals) */
  bleed?: boolean;
}

export function Tile({
  area,
  children,
  variant = "surface",
  className,
  label,
  stickyMobile,
  bleed,
}: TileProps) {
  return (
    <motion.section
      aria-label={label}
      style={{ gridArea: area }}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1], delay: ORDER[area] * 0.04 }}
      className={cn(
        "relative min-w-0 overflow-hidden rounded-tile",
        VARIANTS[variant],
        !bleed && "p-4 md:p-5 xl:p-6",
        area === "hero" && "hero-height",
        stickyMobile &&
          "max-md:fixed max-md:inset-x-3 max-md:bottom-[max(0.75rem,env(safe-area-inset-bottom))] max-md:z-30 max-md:p-3 max-md:shadow-lift",
        className,
      )}
    >
      {children}
    </motion.section>
  );
}

/** Small uppercase label at the top of a tile. */
export function TileLabel({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <h2
      className={cn(
        "mb-3 text-micro font-medium uppercase tracking-[0.12em] text-umber",
        className,
      )}
    >
      {children}
    </h2>
  );
}

/** Full-width detail area below the bento (tables, diffs, timelines). */
export function WorkArea({
  title,
  actions,
  children,
  className,
}: {
  title: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      aria-label={title}
      className={cn(
        "mt-3 rounded-tile border border-ink/10 bg-paper-50 p-4 shadow-tile md:mt-4 md:p-5 xl:p-6",
        className,
      )}
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="display text-display-md max-md:text-[1.25rem]">{title}</h2>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {children}
    </section>
  );
}
