/**
 * Ledger Explorer: a chain of blocks. On a failed verify the bad block cracks
 * and every later link dims (the seq number is always shown in text too).
 */
import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

interface Props extends SceneBaseProps {
  count?: number;
  /** index (0-based, within the shown blocks) of the first bad block, or null */
  badIndex?: number | null;
}

export default function ChainScene({ still, lowDetail, count = 7, badIndex = null }: Props) {
  const n = Math.max(1, Math.min(count, lowDetail ? 5 : 7));
  const group = useRef<THREE.Group>(null);
  const blocks = useRef<(THREE.Group | null)[]>([]);
  const spacing = 1.2;
  useFitCamera(n * spacing + 0.4, 2.2, 1.5);

  useFrame((state) => {
    if (still) return;
    const t = state.clock.getElapsedTime();
    if (group.current) group.current.rotation.y = Math.sin(t * 0.25) * 0.25 - 0.15;
    blocks.current.forEach((b, i) => {
      if (b) b.position.y = Math.sin(t * 1.1 + i * 0.6) * 0.05;
    });
  });

  const x0 = -((n - 1) * spacing) / 2;
  return (
    <>
      <ambientLight intensity={0.8} />
      <hemisphereLight args={[C.paper, C.umber, 0.35]} />
      <directionalLight position={[3, 6, 4]} intensity={1.4} />
      <group ref={group} rotation={[0.25, -0.15, 0]}>
        {Array.from({ length: n }, (_, i) => {
          const bad = badIndex !== null && i === badIndex;
          const after = badIndex !== null && i > badIndex;
          const x = x0 + i * spacing;
          const z = -Math.abs(i - (n - 1) / 2) * 0.12;
          return (
            <group key={i} position={[x, 0, z]}>
              <group ref={(el) => (blocks.current[i] = el)}>
                {bad ? (
                  <>
                    {/* cracked block: two halves pushed apart */}
                    <RoundedBox
                      args={[0.38, 0.78, 0.78]}
                      radius={0.06}
                      position={[-0.24, 0.04, 0]}
                      rotation={[0, 0, 0.12]}
                    >
                      <meshStandardMaterial color={C.ink} roughness={0.6} />
                    </RoundedBox>
                    <RoundedBox
                      args={[0.38, 0.78, 0.78]}
                      radius={0.06}
                      position={[0.24, -0.04, 0]}
                      rotation={[0, 0, -0.1]}
                    >
                      <meshStandardMaterial color={C.ink} roughness={0.6} />
                    </RoundedBox>
                  </>
                ) : (
                  <RoundedBox args={[0.8, 0.8, 0.8]} radius={0.08} smoothness={3}>
                    <meshStandardMaterial
                      color={after ? C.mist : C.paper50}
                      roughness={0.85}
                      transparent={after}
                      opacity={after ? 0.45 : 1}
                    />
                  </RoundedBox>
                )}
                {/* hash stripe on the front face */}
                {!bad && (
                  <mesh position={[0, -0.18, 0.405]}>
                    <planeGeometry args={[0.5, 0.06]} />
                    <meshStandardMaterial
                      color={after ? C.mist : C.umber}
                      transparent
                      opacity={after ? 0.4 : 1}
                    />
                  </mesh>
                )}
              </group>
              {i < n - 1 && (
                <mesh position={[spacing / 2, 0, -0.06]} rotation={[0, Math.PI / 2, 0]}>
                  <torusGeometry args={[0.16, 0.035, 10, 32]} />
                  <meshStandardMaterial
                    color={badIndex !== null && i >= badIndex ? C.mist : C.umber}
                    transparent
                    opacity={badIndex !== null && i >= badIndex ? 0.5 : 1}
                  />
                </mesh>
              )}
            </group>
          );
        })}
      </group>
      <ContactShadows
        position={[0, -0.75, 0]}
        opacity={0.3}
        scale={14}
        blur={2.6}
        far={3}
        color={C.ink}
      />
    </>
  );
}
