/**
 * Phoenix: a paper sheet of question tiles. Quarantined tiles lift out and fade;
 * after a rebuild, replacement tiles settle into the gaps. The diff is always listed
 * in text beside the scene.
 */
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

interface Props extends SceneBaseProps {
  total?: number;
  /** slots (0-based) holding quarantined questions */
  removed?: number[];
  /** true once a rebuilt draft exists: replacement tiles drop in */
  rebuilt?: boolean;
  /** changes to replay the animation */
  phase?: string;
}

const COLS = 9;

export default function RebuildScene({
  still,
  lowDetail,
  total = 45,
  removed = [],
  rebuilt = false,
  phase,
}: Props) {
  const n = Math.min(total, lowDetail ? 36 : 45);
  const rows = Math.ceil(n / COLS);
  const cell = 0.34;
  const w = COLS * cell + 0.5;
  const h = rows * cell + 0.6;
  useFitCamera(w, h + 1.1, 3.2, 1.05);
  const gone = useMemo(() => new Set(removed.filter((i) => i < n)), [removed, n]);
  const start = useRef<{ key: string; t: number | null }>({ key: "", t: null });
  const tiles = useRef<(THREE.Mesh | null)[]>([]);
  const fresh = useRef<(THREE.Mesh | null)[]>([]);
  const group = useRef<THREE.Group>(null);
  const key = `${phase ?? ""}|${[...gone].join(",")}|${rebuilt}`;
  if (start.current.key !== key) start.current = { key, t: null };

  useFrame((state) => {
    const now = state.clock.getElapsedTime();
    if (start.current.t === null) start.current.t = now;
    const p = still ? 10 : now - start.current.t;
    if (group.current && !still) group.current.rotation.z = Math.sin(now * 0.2) * 0.03;
    tiles.current.forEach((m, i) => {
      if (!m) return;
      const mat = m.material as THREE.MeshStandardMaterial;
      if (gone.has(i)) {
        const k = Math.min(1, Math.max(0, (p - 0.2 - (i % 5) * 0.06) / 1.1));
        const e = k * k * (3 - 2 * k);
        m.position.z = 0.03 + e * 1.6;
        m.rotation.x = e * 0.9;
        m.rotation.y = e * ((i % 2) - 0.5) * 1.2;
        mat.opacity = 1 - e;
      } else {
        m.position.z = 0.03;
        mat.opacity = 1;
      }
    });
    fresh.current.forEach((m, i) => {
      if (!m) return;
      const mat = m.material as THREE.MeshStandardMaterial;
      const k = rebuilt ? Math.min(1, Math.max(0, (p - 1.4 - i * 0.12) / 0.8)) : 0;
      const e = 1 - (1 - k) * (1 - k);
      m.position.z = 0.03 + (1 - e) * 1.8;
      mat.opacity = e;
      m.visible = k > 0;
    });
  });

  const pos = (i: number) => {
    const r = Math.floor(i / COLS);
    const c = i % COLS;
    return [(c - (COLS - 1) / 2) * cell, ((rows - 1) / 2 - r) * cell] as const;
  };
  const gaps = [...gone];

  return (
    <>
      <ambientLight intensity={0.8} />
      <hemisphereLight args={[C.paper, C.umber, 0.3]} />
      <directionalLight position={[2, 4, 6]} intensity={1.3} />
      <group ref={group} rotation={[-0.95, 0, 0]}>
        <RoundedBox args={[w, h, 0.03]} radius={0.02}>
          <meshStandardMaterial color={C.paper50} roughness={0.95} />
        </RoundedBox>
        {Array.from({ length: n }, (_, i) => {
          const [x, y] = pos(i);
          return (
            <mesh key={i} ref={(el) => (tiles.current[i] = el)} position={[x, y, 0.03]}>
              <boxGeometry args={[cell * 0.82, cell * 0.62, 0.03]} />
              <meshStandardMaterial
                color={gone.has(i) ? C.ink : C.mist}
                roughness={0.8}
                transparent
              />
            </mesh>
          );
        })}
        {gaps.map((slot, i) => {
          const [x, y] = pos(slot);
          return (
            <mesh
              key={`n${slot}`}
              ref={(el) => (fresh.current[i] = el)}
              position={[x, y, 1.8]}
              visible={false}
            >
              <boxGeometry args={[cell * 0.82, cell * 0.62, 0.03]} />
              <meshStandardMaterial color={C.moss} roughness={0.7} transparent opacity={0} />
            </mesh>
          );
        })}
      </group>
      <ContactShadows
        position={[0, -h * 0.45, 0]}
        opacity={0.22}
        scale={10}
        blur={2.6}
        far={3}
        color={C.ink}
      />
    </>
  );
}
