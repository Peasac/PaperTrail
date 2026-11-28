/**
 * Blueprint shown until a screen's owner builds it. It lays out the bento with what
 * belongs in each tile (DESIGN.md section 8), so the final screen keeps the same shape.
 */
import { useLocation } from "react-router-dom";
import { SCREENS } from "@/routes";
import { BentoGrid, Tile, TileLabel, type BentoTemplate, type TileArea } from "./Bento";
import { StatusChip } from "./StatusChip";
import { NoticeBanner } from "./NoticeBanner";

interface Props {
  tiles: Partial<Record<TileArea, string>>;
  contract: string;
  attribution?: boolean;
  template?: BentoTemplate;
}

export function PlaceholderPage({ tiles, contract, attribution, template = "hub" }: Props) {
  const { pathname } = useLocation();
  const screen = SCREENS.find((s) => s.path === pathname);
  const areas = (Object.keys(tiles) as TileArea[]).filter((a) => a !== "title" && a !== "hero");
  return (
    <BentoGrid template={template}>
      <Tile area="title" label="Screen">
        <TileLabel>{screen?.group}</TileLabel>
        <h1 className="display text-[1.75rem] md:text-display-lg">{screen?.label}</h1>
        <p className="mt-3 max-w-prose text-umber">{screen?.summary}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <StatusChip tone="neutral" label={`Being built by ${screen?.owner}`} />
        </div>
      </Tile>
      <Tile area="hero" variant="mist" label="Hero">
        <TileLabel>Hero</TileLabel>
        <p className="max-w-md text-umber">{tiles.hero}</p>
        <p className="mt-6 text-sm text-umber">
          Contract: <span className="font-mono text-ink">{contract}</span>
        </p>
      </Tile>
      {areas.map((a) => (
        <Tile key={a} area={a} label={a}>
          <TileLabel>{a}</TileLabel>
          <p className="text-sm text-umber">{tiles[a]}</p>
          {a === "card" && attribution && <NoticeBanner className="mt-3" />}
        </Tile>
      ))}
    </BentoGrid>
  );
}
