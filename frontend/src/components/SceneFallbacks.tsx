/**
 * Static stand-ins for the 3D scenes: still renders of the same isometric dioramas
 * (public/illustrations, made from the scenes themselves), shown while a scene loads,
 * without WebGL or on errors. They carry no numbers; the page writes those beside them.
 */
import { cn } from "@/lib/cn";

export type IllustrationName =
  "world" | "handoff" | "press" | "chain" | "evidence" | "towers" | "rebuild" | "attack";

export function Illustration({
  name,
  className,
  fit = "contain",
}: {
  name: IllustrationName;
  className?: string;
  fit?: "contain" | "cover";
}) {
  return (
    <img
      src={`/illustrations/${name}.webp`}
      alt=""
      aria-hidden
      draggable={false}
      decoding="async"
      className={cn(
        "pointer-events-none h-full w-full select-none",
        fit === "contain" ? "object-contain" : "object-cover",
        className,
      )}
    />
  );
}

function Still({ name }: { name: IllustrationName }) {
  return (
    <div className="absolute inset-0 grid place-items-center p-6">
      <Illustration name={name} />
    </div>
  );
}

export function PaperStackFallback() {
  return <Still name="world" />;
}
export function EnvelopeFallback(_props: { alert?: boolean }) {
  return <Still name="press" />;
}
export function ChainFallback(_props: { count?: number; badIndex?: number | null }) {
  return <Still name="chain" />;
}
export function CustodyFallback() {
  return <Still name="world" />;
}
export function TowersFallback(_props: { heights?: number[] }) {
  return <Still name="towers" />;
}
export function RebuildFallback(_props: { removed?: number[] }) {
  return <Still name="rebuild" />;
}
export function HelixFallback(_props: { lit?: number }) {
  return <Still name="evidence" />;
}
export function AttackFallback() {
  return <Still name="attack" />;
}
