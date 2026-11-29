/**
 * Risk Compiler: one stack of paper per insider on an isometric board. Before a
 * compile the stacks stand at each insider's worst case (what the cap limits); after
 * Compile they settle to the share of the chosen paper that insider has actually seen.
 * The glass plane is the cap. Codes and numbers are always listed in text beside it.
 */
import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { IsoStage } from "./iso/IsoStage";
import { Block, Decal, Island, Sheet, Tag } from "./iso/props";
import { labelTexture } from "./iso/textures";

export interface Tower {
  code: string;
  /** height shown now (percent of the paper) */
  pct: number;
  /** highlight (the insider with the highest share) */
  focus?: boolean;
}

interface Props extends SceneBaseProps {
  towers?: Tower[];
  cap?: number;
  /** changes when a new compile lands, so the settle animation replays */
  phase?: string;
}

const H_PER_PCT = 0.045;
const PITCH = 0.62;

function Stack({
  t,
  x,
  z,
  still,
  phase,
}: {
  t: Tower;
  x: number;
  z: number;
  still?: boolean;
  phase?: string;
}) {
  const ref = useRef<THREE.Group>(null);
  const cur = useRef(still ? t.pct : 0);
  useEffect(() => {
    if (!still) cur.current = Math.min(cur.current, t.pct * 0.2);
  }, [phase, still, t.pct]);
  const h = Math.max(0.03, t.pct * H_PER_PCT);
  useFrame((_, dt) => {
    if (!ref.current) return;
    cur.current += (t.pct - cur.current) * (still ? 1 : Math.min(1, dt * 3.2));
    ref.current.scale.y = Math.max(0.02, cur.current / Math.max(t.pct, 0.001));
  });
  const sheets = Math.max(1, Math.round(h / 0.05));
  const tone = t.focus ? C.ink : C.paper50;
  return (
    <group position={[x, 0.03, z]}>
      <group ref={ref}>
        {Array.from({ length: sheets }, (_, i) => (
          <Block
            key={i}
            size={[0.4, h / sheets - 0.004, 0.4]}
            position={[
              Math.sin(i * 1.9 + x) * 0.012,
              (i * h) / sheets,
              Math.cos(i * 2.7 + z) * 0.012,
            ]}
            color={i === sheets - 1 ? tone : i % 2 ? C.paper : C.paper50}
            radius={0.01}
          />
        ))}
      </group>
      <Decal
        map={labelTexture(t.code, {
          bg: t.focus ? C.ink : C.paper50,
          fg: t.focus ? C.paper50 : C.ink,
        })}
        size={[0.34, 0.12]}
        position={[0, 0.002, 0.29]}
        rotation={[-Math.PI / 2, 0, 0]}
      />
    </group>
  );
}

export default function TowersScene({ still, lowDetail, towers = [], cap = 35, phase }: Props) {
  const list = towers.slice(0, lowDetail ? 8 : 14);
  const n = Math.max(1, list.length);
  const cols = n > 7 ? Math.ceil(n / 2) : n;
  const rows = n > 7 ? 2 : 1;
  const w = cols * PITCH + 0.6;
  const d = rows * (PITCH + 0.15) + 0.6;
  const capH = cap * H_PER_PCT + 0.03;
  const focus = list.find((t) => t.focus);
  const slots = useMemo(
    () =>
      list.map((t, i) => {
        const r = Math.floor(i / cols);
        const c = i % cols;
        return { t, x: (c - (cols - 1) / 2) * PITCH, z: (r - (rows - 1) / 2) * (PITCH + 0.15) };
      }),
    [list, cols, rows],
  );
  return (
    <IsoStage size={[w, d, capH + 0.4]} centerY={capH / 3} margin={0.18} shadow={!lowDetail}>
      <Island w={w} d={d} lawn={false} />
      {slots.map(({ t, x, z }) => (
        <Stack key={t.code} t={t} x={x} z={z} still={still} phase={phase} />
      ))}
      <mesh position={[0, capH, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[w - 0.2, d - 0.2]} />
        <meshStandardMaterial
          color={C.steel}
          transparent
          opacity={0.28}
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>
      <lineSegments position={[0, capH, 0]}>
        <edgesGeometry args={[new THREE.BoxGeometry(w - 0.2, 0.001, d - 0.2)]} />
        <lineBasicMaterial color={C.steel} />
      </lineSegments>
      <Tag position={[w / 2 - 0.3, capH + 0.28, -d / 2 + 0.25]} text={`cap ${cap}%`} w={0.6} />
      {focus && (
        <Tag
          position={[
            slots.find((s) => s.t === focus)!.x,
            focus.pct * H_PER_PCT + 0.42,
            slots.find((s) => s.t === focus)!.z,
          ]}
          text={`${focus.code} ${focus.pct.toFixed(1)}%`}
          dark
          w={0.8}
        />
      )}
      {!lowDetail && (
        <Sheet
          position={[-w / 2 + 0.25, 0.01, d / 2 - 0.2]}
          rotation={[-Math.PI / 2, 0, 0.3]}
          seed={5}
          scale={0.7}
        />
      )}
    </IsoStage>
  );
}
