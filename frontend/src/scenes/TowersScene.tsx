/**
 * Risk Compiler: one tower per insider. Before a compile the towers stand at each
 * insider's worst case (what the cap limits); after Compile they drop to the share
 * of the chosen paper that insider has actually seen. The translucent plane is the
 * cap. Codes and numbers are always listed in text next to the scene.
 */
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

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
  /** changes when a new compile lands, so the drop animation replays */
  phase?: string;
}

const H_PER_PCT = 0.11; // world units per percentage point
const MIN_H = 0.04;

export default function TowersScene({ still, lowDetail, towers = [], cap = 20, phase }: Props) {
  const list = towers.slice(0, lowDetail ? 10 : 14);
  const n = Math.max(1, list.length);
  const cols = n > 7 ? Math.ceil(n / 2) : n;
  const rows = n > 7 ? 2 : 1;
  const gap = 0.62;
  const width = cols * gap + 0.6;
  useFitCamera(width, cap * H_PER_PCT * 1.6 + 0.8, 2.2, 1.1);

  const meshes = useRef<(THREE.Group | null)[]>([]);
  const current = useRef<number[]>([]);
  const group = useRef<THREE.Group>(null);
  const plane = useRef<THREE.MeshStandardMaterial>(null);
  const capH = cap * H_PER_PCT;

  const layout = useMemo(
    () =>
      list.map((_, i) => {
        const r = Math.floor(i / cols);
        const c = i % cols;
        const x = (c - (cols - 1) / 2) * gap;
        const z = rows === 2 ? (r === 0 ? -0.36 : 0.36) : 0;
        return [x + (r === 1 ? gap / 2 : 0), z] as const;
      }),
    [list, cols, rows],
  );

  // replay: start from where the towers are, ease to the new heights
  const targets = list.map((t) => Math.max(MIN_H, t.pct * H_PER_PCT));
  const key = phase ?? "";
  const lastKey = useRef<string | null>(null);
  if (lastKey.current !== key) {
    lastKey.current = key;
    if (current.current.length !== targets.length || still) current.current = [...targets];
  }

  useFrame((state, delta) => {
    const t = state.clock.getElapsedTime();
    if (group.current && !still) group.current.rotation.y = Math.sin(t * 0.18) * 0.18 - 0.2;
    targets.forEach((h, i) => {
      const cur = current.current[i] ?? h;
      const next = still ? h : cur + (h - cur) * Math.min(1, delta * 3.2);
      current.current[i] = next;
      const g = meshes.current[i];
      if (g) {
        g.scale.y = next;
        g.position.y = next / 2;
      }
    });
    if (plane.current && !still) plane.current.opacity = 0.22 + Math.sin(t * 1.4) * 0.04;
  });

  return (
    <>
      <ambientLight intensity={0.75} />
      <hemisphereLight args={[C.paper, C.umber, 0.35]} />
      <directionalLight position={[3, 7, 5]} intensity={1.35} />
      <group ref={group} position={[0, -capH / 2 - 0.1, 0]} rotation={[0.08, -0.2, 0]}>
        {/* base slab */}
        <RoundedBox
          args={[width, 0.08, rows === 2 ? 1.5 : 0.9]}
          radius={0.03}
          position={[0, -0.04, 0]}
        >
          <meshStandardMaterial color={C.paper50} roughness={0.95} />
        </RoundedBox>
        {list.map((tw, i) => {
          const [x, z] = layout[i]!;
          const over = tw.pct > cap;
          const color = over ? C.ink : tw.pct === 0 ? C.mist : C.moss;
          return (
            <group key={tw.code} position={[x, 0, z]}>
              <group
                ref={(el) => (meshes.current[i] = el)}
                scale={[1, current.current[i] ?? MIN_H, 1]}
              >
                <mesh>
                  <boxGeometry args={[0.36, 1, 0.36]} />
                  <meshStandardMaterial color={color} roughness={0.7} />
                </mesh>
              </group>
            </group>
          );
        })}
        {/* the cap plane */}
        <mesh position={[0, capH, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[width + 0.3, rows === 2 ? 1.8 : 1.2]} />
          <meshStandardMaterial
            ref={plane}
            color={C.steel}
            transparent
            opacity={0.24}
            side={THREE.DoubleSide}
            depthWrite={false}
          />
        </mesh>
        <mesh position={[0, capH, (rows === 2 ? 0.9 : 0.6) + 0.001]}>
          <planeGeometry args={[width + 0.3, 0.012]} />
          <meshBasicMaterial color={C.steel} />
        </mesh>
      </group>
      <ContactShadows
        position={[0, -capH / 2 - 0.16, 0]}
        opacity={0.28}
        scale={12}
        blur={2.4}
        far={4}
        color={C.ink}
      />
    </>
  );
}
