/**
 * Phoenix: the paper as a board of question cards on an isometric desk. Quarantined
 * questions lift out and fly to the quarantine tray; once a rebuild exists, fair
 * replacements drop into their slots. Counts are also written beside the scene.
 */
import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { IsoStage } from "./iso/IsoStage";
import { Block, Decal, Island, Lamp, Tag } from "./iso/props";
import { labelTexture, pageTexture } from "./iso/textures";

interface Props extends SceneBaseProps {
  total?: number;
  /** slots (0-based) holding quarantined questions */
  removed?: number[];
  /** true once a rebuilt draft exists: replacement cards drop in */
  rebuilt?: boolean;
  /** changes to replay the animation */
  phase?: string;
}

const COLS = 9;
const CW = 0.34;
const CD = 0.42;
const TRAY: [number, number, number] = [2.35, 0.2, -0.9];

function Card({
  slot,
  x,
  z,
  out,
  rebuilt,
  still,
  phase,
}: {
  slot: number;
  x: number;
  z: number;
  out: boolean;
  rebuilt: boolean;
  still?: boolean;
  phase?: string;
}) {
  const leaving = useRef<THREE.Group>(null);
  const arriving = useRef<THREE.Group>(null);
  const t = useRef(still ? 1 : 0);
  useEffect(() => {
    if (!still) t.current = 0;
  }, [phase, still]);
  const tex = useMemo(() => pageTexture(slot + 40), [slot]);
  useFrame((_, dt) => {
    t.current = Math.min(1, t.current + (still ? 1 : dt * 0.6));
    const k = t.current;
    if (leaving.current && out) {
      const u = THREE.MathUtils.smoothstep(k, 0.1, 0.7);
      const lift = Math.sin(Math.min(u * 1.4, 1) * Math.PI * 0.5) * 0.55;
      const fly = rebuilt ? THREE.MathUtils.smoothstep(k, 0.35, 0.95) : 0;
      leaving.current.position.set(
        x + (TRAY[0] - x) * fly,
        0.06 + lift * (1 - fly) + TRAY[1] * fly + Math.sin(fly * Math.PI) * 0.6,
        z + (TRAY[2] - z) * fly,
      );
      leaving.current.rotation.z = (1 - fly) * 0.15 * Math.sin(slot);
    }
    if (arriving.current) {
      const u = THREE.MathUtils.smoothstep(k, 0.55, 1);
      arriving.current.position.set(x, 0.06 + (1 - u) * 1.4, z);
      arriving.current.visible = u > 0.001;
    }
  });
  return (
    <>
      <group ref={leaving} position={[x, 0.06, z]}>
        <Block size={[CW, 0.03, CD]} color={out ? C.ink : C.paper50} radius={0.01} />
        <mesh position={[0, 0.032, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[CW * 0.86, CD * 0.86]} />
          <meshStandardMaterial map={tex} roughness={0.95} transparent opacity={out ? 0.35 : 1} />
        </mesh>
      </group>
      {out && rebuilt && (
        <group ref={arriving} position={[x, 1.4, z]}>
          <Block size={[CW, 0.03, CD]} color={C.moss} radius={0.01} />
          <mesh position={[0, 0.032, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[CW * 0.86, CD * 0.86]} />
            <meshStandardMaterial map={pageTexture(slot + 400)} roughness={0.95} />
          </mesh>
        </group>
      )}
    </>
  );
}

export default function RebuildScene({
  still,
  lowDetail,
  total = 45,
  removed = [],
  rebuilt = false,
  phase,
}: Props) {
  const rows = Math.ceil(total / COLS);
  const out = useMemo(() => new Set(removed), [removed]);
  const bw = COLS * (CW + 0.06) + 0.3;
  const bd = rows * (CD + 0.06) + 0.3;
  return (
    <IsoStage size={[bw + 1.4, bd + 0.4, 1.0]} centerY={0.2} shadow={!lowDetail}>
      <Island w={bw + 1.5} d={bd + 0.5} lawn={false} />
      <group position={[-0.55, 0, 0]}>
        <Block size={[bw, 0.04, bd]} position={[0, 0.02, 0]} color={C.paper} radius={0.03} />
        {Array.from({ length: total }, (_, i) => {
          const c = i % COLS;
          const r = Math.floor(i / COLS);
          const x = (c - (COLS - 1) / 2) * (CW + 0.06);
          const z = (r - (rows - 1) / 2) * (CD + 0.06);
          return (
            <Card
              key={i}
              slot={i}
              x={x}
              z={z}
              out={out.has(i)}
              rebuilt={rebuilt}
              still={still}
              phase={phase}
            />
          );
        })}
      </group>
      {/* quarantine tray */}
      <group position={[TRAY[0], 0, TRAY[2]]}>
        <Block size={[0.8, 0.16, 0.7]} color={C.ink} radius={0.03} />
        <Block size={[0.7, 0.04, 0.6]} position={[0, 0.14, 0]} color={C.umber} radius={0.02} />
        <Decal
          map={labelTexture("QUARANTINE", { bg: C.ink, fg: C.paper50, w: 400 })}
          size={[0.64, 0.15]}
          position={[0, 0.08, 0.351]}
        />
      </group>
      <Tag
        position={[TRAY[0], 1.05, TRAY[2]]}
        text={
          removed.length
            ? `${removed.length} out${rebuilt ? ` · ${removed.length} in` : ""}`
            : "0 leaked on paper"
        }
        dark={removed.length > 0 && !rebuilt}
        w={rebuilt ? 0.9 : 0.75}
      />
      {!lowDetail && <Lamp position={[TRAY[0] + 0.1, 0, TRAY[2] + 1.1]} />}
    </IsoStage>
  );
}
