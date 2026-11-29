/**
 * Forensic Lab: an isometric evidence desk. The leaked page lies under a magnifying
 * glass; every matched question position stands in front of it as a numbered evidence
 * marker: moss for a match to our paper, steel when the version was read, ink for a
 * decoy, mist for generic items. Insider copies wait in trays behind. Every count is
 * also listed in text next to the scene.
 */
import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { IsoStage } from "./iso/IsoStage";
import { Block, BookletStack, Decal, Island, Lamp, Sheet, Tag } from "./iso/props";
import { labelTexture } from "./iso/textures";

export type Bead = "plain" | "match" | "version" | "decoy" | "generic";

interface Props extends SceneBaseProps {
  beads?: Bead[];
  phase?: string;
}

const TONE: Record<Bead, { bg: string; fg: string }> = {
  plain: { bg: C.paper50, fg: C.umber },
  match: { bg: C.moss, fg: C.paper50 },
  version: { bg: C.steel, fg: C.ink },
  decoy: { bg: C.ink, fg: C.paper50 },
  generic: { bg: C.mist, fg: C.umber },
};

/** A folded evidence tent card with its number on both faces. */
function Marker({
  n,
  kind,
  position,
  delay,
  still,
  phase,
}: {
  n: number;
  kind: Bead;
  position: [number, number, number];
  delay: number;
  still?: boolean;
  phase?: string;
}) {
  const ref = useRef<THREE.Group>(null);
  const t = useRef(still ? 10 : 0);
  useEffect(() => {
    if (!still) t.current = 0;
  }, [phase, still]);
  const { bg, fg } = TONE[kind];
  const face = useMemo(() => labelTexture(String(n), { bg, fg, w: 128 }), [n, bg, fg]);
  useFrame((_, dt) => {
    if (!ref.current) return;
    t.current += still ? 0 : dt;
    const u = THREE.MathUtils.smoothstep(t.current - delay, 0, 0.35);
    ref.current.scale.setScalar(0.6 + 0.4 * u);
    ref.current.position.y = position[1] + (1 - u) * 0.25;
    ref.current.visible = still || t.current > delay;
  });
  const lean = 0.42;
  return (
    <group ref={ref} position={position}>
      {[1, -1].map((s) => (
        <group key={s} rotation={[s * lean, 0, 0]} position={[0, 0, 0]}>
          <mesh position={[0, 0.09, s * 0.001]} castShadow>
            <boxGeometry args={[0.16, 0.19, 0.008]} />
            <meshStandardMaterial color={bg} roughness={0.8} />
          </mesh>
          <mesh position={[0, 0.09, s * 0.006]} rotation={[0, s > 0 ? 0 : Math.PI, 0]}>
            <planeGeometry args={[0.13, 0.1]} />
            <meshBasicMaterial map={face} />
          </mesh>
        </group>
      ))}
    </group>
  );
}

function Magnifier({ still }: { still?: boolean }) {
  const ref = useRef<THREE.Group>(null);
  useFrame((s) => {
    if (!ref.current || still) return;
    const t = s.clock.getElapsedTime() * 0.4;
    ref.current.position.set(-0.1 + Math.sin(t) * 0.25, 0.42, -0.15 + Math.cos(t * 1.3) * 0.15);
  });
  return (
    <group ref={ref} position={[-0.1, 0.42, -0.15]} rotation={[0, 0.6, 0]}>
      <mesh rotation={[Math.PI / 2, 0, 0]} castShadow>
        <torusGeometry args={[0.26, 0.035, 12, 48]} />
        <meshStandardMaterial color={C.ink} roughness={0.4} metalness={0.3} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[0.24, 40]} />
        <meshStandardMaterial color={C.steel} transparent opacity={0.28} roughness={0.05} />
      </mesh>
      <mesh position={[0.42, 0, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.04, 0.05, 0.36, 16]} />
        <meshStandardMaterial color={C.umber} roughness={0.6} />
      </mesh>
    </group>
  );
}

export default function HelixScene({ still, lowDetail, beads = [], phase }: Props) {
  const list = beads.slice(0, lowDetail ? 10 : 16);
  const shown = list.length ? list : (["plain", "plain", "plain"] as Bead[]);
  const perRow = 8;
  const counts = {
    match: list.filter((b) => b !== "plain" && b !== "generic").length,
    decoy: list.filter((b) => b === "decoy").length,
  };
  return (
    <IsoStage size={[4.2, 3.2, 1.2]} centerY={0.25} shadow={!lowDetail}>
      <Island w={4.2} d={3.2} lawn={false} />
      {/* the desk top */}
      <Block size={[3.6, 0.05, 2.6]} position={[0, 0.0, 0]} color={C.umber} radius={0.03} />
      <group position={[0, 0.05, 0]}>
        <Sheet
          position={[-0.1, 0.012, -0.15]}
          rotation={[-Math.PI / 2, 0, 0.18]}
          seed={77}
          scale={1.5}
          tint={C.paper}
        />
        <Magnifier still={still} />
        {shown.map((b, i) => {
          const r = Math.floor(i / perRow);
          const c = i % perRow;
          return (
            <Marker
              key={`${phase}-${i}`}
              n={i + 1}
              kind={b}
              position={[(c - (perRow - 1) / 2) * 0.36, 0.0, 0.62 + r * 0.38]}
              delay={i * 0.07}
              still={still}
              phase={phase}
            />
          );
        })}
        {/* insider copies in trays behind */}
        {[-1.25, -0.55, 0.55, 1.25].map((x, i) => (
          <group key={x} position={[x, 0, -0.95]}>
            <Block size={[0.54, 0.05, 0.7]} color={C.ink} radius={0.015} />
            <group position={[0, 0.05, 0]} scale={0.9}>
              <BookletStack count={3 + (i % 2)} seed={90 + i} />
            </group>
          </group>
        ))}
        <Decal
          map={labelTexture("INSIDER COPIES", { bg: C.paper50, fg: C.ink, w: 520 })}
          size={[0.9, 0.17]}
          position={[0, 0.006, -0.48]}
          rotation={[-Math.PI / 2, 0, 0]}
        />
      </group>
      {list.length > 0 && (
        <Tag
          position={[1.3, 1.1, 0.4]}
          text={`${counts.match} matched${counts.decoy ? ` · ${counts.decoy} decoy` : ""}`}
          dark={counts.decoy > 0}
          w={counts.decoy ? 1.2 : 0.9}
        />
      )}
      {!lowDetail && <Lamp position={[1.75, 0.05, -1.15]} />}
    </IsoStage>
  );
}
