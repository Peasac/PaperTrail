/**
 * Login: question papers leave the setter's stack one by one and travel along a
 * drawn trail into a sealed container. "Every paper leaves a trail", literally:
 * the line behind each sheet is the custody record being written.
 */
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

const SHEETS = 4;
const SEGMENTS = 200;
const RADIAL = 6;
const TRAIL = 0.28; // fraction of the curve each sheet's bright trail covers

export default function TrailScene({ still, lowDetail }: SceneBaseProps) {
  useFitCamera(6.2, 3.6, 2.6, 1.0);
  const curve = useMemo(
    () =>
      new THREE.CatmullRomCurve3([
        new THREE.Vector3(-2.4, 0.42, 0.4),
        new THREE.Vector3(-1.6, 1.5, -0.6),
        new THREE.Vector3(-0.2, 0.9, 0.9),
        new THREE.Vector3(0.9, 1.7, -0.4),
        new THREE.Vector3(2.0, 1.2, 0.3),
        new THREE.Vector3(2.4, 0.5, 0),
      ]),
    [],
  );
  const faint = useMemo(
    () => new THREE.TubeGeometry(curve, SEGMENTS, 0.008, RADIAL, false),
    [curve],
  );
  const trails = useMemo(
    () =>
      Array.from(
        { length: SHEETS },
        () => new THREE.TubeGeometry(curve, SEGMENTS, 0.016, RADIAL, false),
      ),
    [curve],
  );
  const sheets = useRef<(THREE.Mesh | null)[]>([]);
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const stack = lowDetail ? 7 : 11;

  useFrame((state) => {
    const time = still ? 1.7 : state.clock.getElapsedTime();
    for (let i = 0; i < SHEETS; i++) {
      const t = (((time * 0.11 + i / SHEETS) % 1) + 1) % 1;
      const m = sheets.current[i];
      const p = curve.getPointAt(t);
      const tangent = curve.getTangentAt(t);
      if (m) {
        tmp.position.copy(p);
        tmp.lookAt(p.clone().add(tangent));
        tmp.rotateX(Math.PI / 2 + Math.sin(time * 3 + i) * 0.25);
        m.position.copy(tmp.position);
        m.quaternion.copy(tmp.quaternion);
        const s = t > 0.92 ? (1 - t) / 0.08 : t < 0.05 ? t / 0.05 : 1; // shrink into the box
        m.scale.setScalar(Math.max(0.05, s));
      }
      const g = trails[i]!;
      const per = RADIAL * 6;
      const start = Math.max(0, Math.floor((t - TRAIL) * SEGMENTS));
      const end = Math.floor(t * SEGMENTS);
      g.setDrawRange(start * per, Math.max(0, end - start) * per);
    }
  });

  return (
    <>
      <ambientLight intensity={0.85} />
      <hemisphereLight args={[C.paper, C.umber, 0.35]} />
      <directionalLight position={[3, 6, 4]} intensity={1.4} />
      <group rotation={[0.12, -0.25, 0]}>
        {/* the setter's stack */}
        {Array.from({ length: stack }, (_, i) => (
          <mesh
            key={i}
            position={[-2.4, i * 0.035, 0.4]}
            rotation={[0, Math.sin(i * 2.3) * 0.06, 0]}
          >
            <boxGeometry args={[0.9, 0.022, 1.2]} />
            <meshStandardMaterial color={i % 4 === 0 ? C.mist : C.paper50} roughness={0.95} />
          </mesh>
        ))}
        <mesh geometry={faint}>
          <meshStandardMaterial color={C.umber} transparent opacity={0.3} />
        </mesh>
        {trails.map((g, i) => (
          <mesh key={i} geometry={g}>
            <meshStandardMaterial color={C.ink} roughness={0.5} />
          </mesh>
        ))}
        {Array.from({ length: SHEETS }, (_, i) => (
          <mesh key={i} ref={(el) => (sheets.current[i] = el)}>
            <boxGeometry args={[0.5, 0.012, 0.66]} />
            <meshStandardMaterial color={C.paper50} roughness={0.9} side={THREE.DoubleSide} />
          </mesh>
        ))}
        {/* the sealed container */}
        <group position={[2.45, 0.28, 0]}>
          <RoundedBox args={[1.0, 0.56, 0.8]} radius={0.04}>
            <meshStandardMaterial color={C.umber} roughness={0.8} />
          </RoundedBox>
          <mesh position={[0, 0.285, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[0.86, 0.66]} />
            <meshStandardMaterial color={C.ink} />
          </mesh>
          <mesh position={[0, 0.02, 0.405]}>
            <boxGeometry args={[0.34, 0.2, 0.01]} />
            <meshStandardMaterial color={C.paper50} />
          </mesh>
          <mesh position={[0, 0.02, 0.412]}>
            <circleGeometry args={[0.06, 24]} />
            <meshStandardMaterial color={C.moss} />
          </mesh>
        </group>
      </group>
      <ContactShadows
        position={[0, -0.02, 0]}
        opacity={0.3}
        scale={10}
        blur={2.6}
        far={3}
        color={C.ink}
      />
    </>
  );
}
