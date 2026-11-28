/**
 * Forensic Lab: a paper sheet with a double helix of question positions rising
 * through it. Matched positions light up: moss for a match to our paper, steel
 * when the version was read, ink for a decoy, mist for generic items. Every count
 * is also listed in text next to the scene.
 */
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

export type Bead = "plain" | "match" | "version" | "decoy" | "generic";

interface Props extends SceneBaseProps {
  beads?: Bead[];
  phase?: string;
}

const COLOR: Record<Bead, string> = {
  plain: C.paper50,
  match: C.moss,
  version: C.steel,
  decoy: C.ink,
  generic: C.mist,
};

export default function HelixScene({ still, lowDetail, beads = [], phase }: Props) {
  const list = useMemo(
    () => (beads.length ? beads : Array<Bead>(16).fill("plain")).slice(0, lowDetail ? 24 : 40),
    [beads, lowDetail],
  );
  const n = list.length;
  const height = 3.2;
  useFitCamera(2.6, height + 0.6, 0.6, 1.1);
  const group = useRef<THREE.Group>(null);
  const items = useRef<(THREE.Mesh | null)[]>([]);
  const start = useRef<{ key: string; t: number | null }>({ key: "", t: null });
  const key = `${phase}|${list.join(",")}`;
  if (start.current.key !== key) start.current = { key, t: null };

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (start.current.t === null) start.current.t = t;
    const p = still ? 99 : t - start.current.t;
    if (group.current && !still) group.current.rotation.y = t * 0.35;
    items.current.forEach((m, i) => {
      if (!m) return;
      const lit = list[i] !== "plain";
      const k = Math.min(1, Math.max(0, (p - i * 0.05) / 0.5));
      const s = lit ? 0.6 + 0.4 * k + (still ? 0 : Math.sin(t * 3 + i) * 0.04 * k) : 0.55;
      m.scale.setScalar(s);
    });
  });

  return (
    <>
      <ambientLight intensity={0.8} />
      <hemisphereLight args={[C.paper, C.umber, 0.35]} />
      <directionalLight position={[3, 5, 4]} intensity={1.3} />
      {/* the sheet the questions came from */}
      <RoundedBox
        args={[2.1, 2.8, 0.03]}
        radius={0.02}
        position={[0, 0, -0.05]}
        rotation={[0, 0.25, 0]}
      >
        <meshStandardMaterial color={C.paper50} roughness={0.95} transparent opacity={0.72} />
      </RoundedBox>
      {Array.from({ length: 9 }, (_, i) => (
        <mesh key={i} position={[-0.05, 1.05 - i * 0.26, -0.03]} rotation={[0, 0.25, 0]}>
          <planeGeometry args={[1.5 - (i % 3) * 0.25, 0.05]} />
          <meshStandardMaterial color={C.umber} transparent opacity={0.28} />
        </mesh>
      ))}
      <group ref={group}>
        {list.map((b, i) => {
          const a = i * 0.62;
          const y = -height / 2 + (i / Math.max(n - 1, 1)) * height;
          const side = i % 2 ? 1 : -1;
          const x = Math.cos(a) * 0.62 * side;
          const z = Math.sin(a) * 0.62 * side;
          return (
            <group key={i}>
              <mesh ref={(el) => (items.current[i] = el)} position={[x, y, z]}>
                {b === "decoy" ? (
                  <octahedronGeometry args={[0.11]} />
                ) : (
                  <sphereGeometry args={[0.09, 16, 12]} />
                )}
                <meshStandardMaterial
                  color={COLOR[b]}
                  roughness={0.5}
                  emissive={b === "match" || b === "version" ? COLOR[b] : "#000"}
                  emissiveIntensity={0.15}
                />
              </mesh>
              {i % 2 === 1 && (
                <mesh position={[0, y - height / n / 2, 0]} rotation={[0, -a, Math.PI / 2]}>
                  <cylinderGeometry args={[0.012, 0.012, 1.24, 6]} />
                  <meshStandardMaterial color={C.umber} transparent opacity={0.35} />
                </mesh>
              )}
            </group>
          );
        })}
      </group>
      <ContactShadows
        position={[0, -height / 2 - 0.25, 0]}
        opacity={0.25}
        scale={6}
        blur={2.4}
        far={3}
        color={C.ink}
      />
    </>
  );
}
