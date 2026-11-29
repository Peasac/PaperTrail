/**
 * Every hero scene, lazy-loaded by name (DESIGN.md section 6 lists one per screen).
 * Add a scene: create scenes/<Name>Scene.tsx (default export, props include SceneBaseProps)
 * and register it here. Owners of P2/P3 screens add theirs the same way.
 */
import { lazy, type ComponentType, type LazyExoticComponent } from "react";

export interface SceneBaseProps {
  /** prefers-reduced-motion: render one still frame, no animation */
  still?: boolean;
  /** phones: fewer segments, smaller counts */
  lowDetail?: boolean;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyScene = LazyExoticComponent<ComponentType<any>>;

export const SCENES = {
  paperStack: lazy(() => import("./PaperStackScene")),
  envelope: lazy(() => import("./EnvelopeScene")),
  chain: lazy(() => import("./ChainScene")),
  custody: lazy(() => import("./CustodyScene")),
  trail: lazy(() => import("./TrailScene")),
  towers: lazy(() => import("./TowersScene")),
  rebuild: lazy(() => import("./RebuildScene")),
  helix: lazy(() => import("./HelixScene")),
  attack: lazy(() => import("./AttackScene")),
  world: lazy(() => import("./WorldScene")),
  handoff: lazy(() => import("./HandoffScene")),
  press: lazy(() => import("./PressScene")),
} satisfies Record<string, AnyScene>;

export type SceneName = keyof typeof SCENES;

/** Scenes drawn on the isometric stage (orthographic camera, shadows). */
export const ISO_SCENES = new Set<SceneName>([
  "world",
  "towers",
  "handoff",
  "press",
  "rebuild",
  "helix",
  "attack",
  "chain",
]);
