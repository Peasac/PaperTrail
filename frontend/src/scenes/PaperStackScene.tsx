/** Login: a stack of sealed papers with a fine trail tracing around them. */
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

export default function PaperStackScene({ still, lowDetail }: SceneBaseProps) {
  const group = useRef<THREE.Group>(null);
  const tracer = useRef<THREE.Mesh>(null);
  const sheets = lowDetail ? 9 : 14;
  useFitCamera(4.6, 3.4, 1.8, 1.05);

  const curve = useMemo(() => {
    const pts: THREE.Vector3[] = [];
    for (let i = 0; i <= 64; i++) {
      const t = i / 64;
      const a = t * Math.PI * 3.2;
      const r = 2.0 + Math.sin(t * Math.PI * 2) * 0.25;
      pts.push(new THREE.Vector3(Math.cos(a) * r, -0.2 + t * 1.4, Math.sin(a) * r * 0.8));
    }
    return new THREE.CatmullRomCurve3(pts);
  }, []);
  const tube = useMemo(
    () => new THREE.TubeGeometry(curve, lowDetail ? 120 : 260, 0.012, 6, false),
    [curve, lowDetail],
  );

  useFrame((state) => {
    if (still) return;
    const t = state.clock.getElapsedTime();
    if (group.current) group.current.rotation.y = t * 0.12;
    if (tracer.current) tracer.current.position.copy(curve.getPointAt((t * 0.06) % 1));
  });

  return (
    <>
      <ambientLight intensity={0.75} />
      <hemisphereLight args={[C.paper, C.umber, 0.35]} />
      <directionalLight position={[3, 6, 3]} intensity={1.5} />
      <group ref={group} rotation={[0.18, 0.4, 0]} position={[0, -0.35, 0]}>
        {Array.from({ length: sheets }, (_, i) => (
          <mesh
            key={i}
            position={[Math.sin(i * 1.7) * 0.03, i * 0.04, Math.cos(i * 1.3) * 0.03]}
            rotation={[0, Math.sin(i * 2.1) * 0.07, 0]}
          >
            <boxGeometry args={[2.1, 0.02, 2.9]} />
            <meshStandardMaterial color={i % 3 === 0 ? C.mist : C.paper50} roughness={0.95} />
          </mesh>
        ))}
        {/* printed lines on the top sheet */}
        {Array.from({ length: 7 }, (_, i) => (
          <mesh key={`l${i}`} position={[-0.15, sheets * 0.04 + 0.002, -1.0 + i * 0.28]}>
            <boxGeometry args={[i % 3 === 2 ? 1.0 : 1.5, 0.004, 0.05]} />
            <meshStandardMaterial color={C.mist} roughness={1} />
          </mesh>
        ))}
        {/* seal */}
        <mesh position={[0.72, sheets * 0.04 + 0.02, 1.05]}>
          <cylinderGeometry args={[0.2, 0.2, 0.04, 32]} />
          <meshStandardMaterial color={C.moss} roughness={0.6} />
        </mesh>
        <mesh geometry={tube}>
          <meshStandardMaterial color={C.ink} roughness={0.5} />
        </mesh>
        <mesh ref={tracer} position={curve.getPointAt(0.3)}>
          <sphereGeometry args={[0.055, 16, 16]} />
          <meshStandardMaterial color={C.moss} emissive={C.moss} emissiveIntensity={0.25} />
        </mesh>
      </group>
      <ContactShadows
        position={[0, -0.6, 0]}
        opacity={0.35}
        scale={9}
        blur={2.6}
        far={3}
        color={C.ink}
      />
    </>
  );
}
