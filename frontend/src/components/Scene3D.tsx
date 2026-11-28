/**
 * Lazy three.js hero scene (DESIGN.md section 6). Owner: P1.
 *
 *   <Scene3D scene="chain" props={{ count: 9, badIndex: 4 }} label="Hash chain"
 *            fallback={<ChainFallback />} />
 *
 * - three.js loads in its own chunk, only when a scene is rendered
 * - static fallback while loading, without WebGL, on errors
 * - prefers-reduced-motion: one still frame
 * - pauses when the tile is off screen or the tab is hidden
 * - the canvas is aria-hidden: the meaning must be in text next to it
 */
import { Component, Suspense, lazy, useEffect, useRef, useState, type ReactNode } from "react";
import { useReducedMotion } from "framer-motion";
import type { SceneName } from "@/scenes/registry";
import { cn } from "@/lib/cn";

const CanvasHost = lazy(() => import("@/scenes/CanvasHost"));

let webglOk: boolean | null = null;
function hasWebGL(): boolean {
  if (webglOk !== null) return webglOk;
  try {
    const c = document.createElement("canvas");
    webglOk = !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    webglOk = false;
  }
  return webglOk;
}

class SceneBoundary extends Component<
  { fallback: ReactNode; children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}

function useActive(ref: React.RefObject<HTMLElement>) {
  const [onScreen, setOnScreen] = useState(true);
  const [visible, setVisible] = useState(() => document.visibilityState !== "hidden");
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) => setOnScreen(!!e?.isIntersecting), {
      threshold: 0.05,
    });
    io.observe(el);
    return () => io.disconnect();
  }, [ref]);
  useEffect(() => {
    const on = () => setVisible(document.visibilityState !== "hidden");
    document.addEventListener("visibilitychange", on);
    return () => document.removeEventListener("visibilitychange", on);
  }, []);
  return onScreen && visible;
}

function useIsPhone() {
  const [phone, setPhone] = useState(
    () => typeof window !== "undefined" && window.matchMedia?.("(max-width: 767px)").matches,
  );
  useEffect(() => {
    const mq = window.matchMedia?.("(max-width: 767px)");
    if (!mq) return;
    const on = () => setPhone(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return !!phone;
}

export interface Scene3DProps {
  scene: SceneName;
  props?: Record<string, unknown>;
  fallback: ReactNode;
  label: string;
  className?: string;
}

export function Scene3D({ scene, props, fallback, label, className }: Scene3DProps) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = !!useReducedMotion();
  const active = useActive(ref);
  const phone = useIsPhone();
  const canRender = typeof window !== "undefined" && hasWebGL();
  const fallbackLayer = <div className="absolute inset-0">{fallback}</div>;

  return (
    <div
      ref={ref}
      className={cn("absolute inset-0", className)}
      aria-hidden="true"
      data-scene={scene}
    >
      <span className="sr-only">{label}</span>
      {canRender ? (
        <SceneBoundary fallback={fallbackLayer}>
          <Suspense fallback={fallbackLayer}>
            <CanvasHost
              scene={scene}
              sceneProps={{ ...props, still: reduced, lowDetail: phone }}
              frameloop={reduced || !active ? "demand" : "always"}
              dpr={phone ? [1, 1] : [1, 1.5]}
            />
          </Suspense>
        </SceneBoundary>
      ) : (
        fallbackLayer
      )}
    </div>
  );
}
