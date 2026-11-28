/** Command Centre: a sealed envelope; the seal ring turns ink while a red alert is open. */
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

interface Props extends SceneBaseProps {
  alert?: boolean;
}

/** A QR-like pattern drawn once onto a canvas (decorative; not a real code). */
function useQrTexture() {
  return useMemo(() => {
    const n = 21;
    const px = 12;
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = n * px;
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = C.paper50;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = C.ink;
    let seed = 7;
    const rand = () => (seed = (seed * 9301 + 49297) % 233280) / 233280;
    const finder = (x: number, y: number) => {
      ctx.fillRect(x * px, y * px, 7 * px, 7 * px);
      ctx.fillStyle = C.paper50;
      ctx.fillRect((x + 1) * px, (y + 1) * px, 5 * px, 5 * px);
      ctx.fillStyle = C.ink;
      ctx.fillRect((x + 2) * px, (y + 2) * px, 3 * px, 3 * px);
    };
    for (let y = 0; y < n; y++)
      for (let x = 0; x < n; x++) {
        const inFinder = (x < 8 && y < 8) || (x > 12 && y < 8) || (x < 8 && y > 12);
        if (!inFinder && rand() > 0.52) ctx.fillRect(x * px, y * px, px, px);
      }
    finder(0, 0);
    finder(14, 0);
    finder(0, 14);
    const tex = new THREE.CanvasTexture(canvas);
    tex.magFilter = THREE.NearestFilter;
    return tex;
  }, []);
}

export default function EnvelopeScene({ still, alert = false }: Props) {
  const group = useRef<THREE.Group>(null);
  const ring = useRef<THREE.Mesh>(null);
  const qr = useQrTexture();
  const flap = useMemo(() => {
    const s = new THREE.Shape();
    s.moveTo(-1.5, 0);
    s.lineTo(1.5, 0);
    s.lineTo(0, -1.15);
    s.closePath();
    return new THREE.ExtrudeGeometry(s, { depth: 0.02, bevelEnabled: false });
  }, []);
  const sealColor = alert ? C.ink : C.moss;
  useFitCamera(3.6, 3.2, 1.2);

  useFrame((state) => {
    if (still) return;
    const t = state.clock.getElapsedTime();
    if (group.current) {
      group.current.rotation.y = Math.sin(t * 0.35) * 0.35;
      group.current.position.y = Math.sin(t * 0.8) * 0.06;
    }
    if (ring.current) {
      ring.current.rotation.z = t * (alert ? 1.2 : 0.4);
      const s = alert ? 1 + Math.sin(t * 4) * 0.04 : 1;
      ring.current.scale.set(s, s, s);
    }
  });

  return (
    <>
      <ambientLight intensity={1.0} />
      <hemisphereLight args={[C.paper, C.umber, 0.35]} />
      <directionalLight position={[2, 5, 4]} intensity={1.4} />
      <group ref={group}>
        <group rotation={[0.95, 0, 0]}>
          <RoundedBox args={[3, 2, 0.08]} radius={0.03} smoothness={3}>
            <meshStandardMaterial color={C.paper50} roughness={0.9} />
          </RoundedBox>
          <mesh geometry={flap} position={[0, 1, 0.04]}>
            <meshStandardMaterial color={C.paper} roughness={0.9} />
          </mesh>
          {/* seal on the flap tip */}
          <group position={[0, -0.15, 0.1]}>
            <mesh rotation={[Math.PI / 2, 0, 0]}>
              <cylinderGeometry args={[0.42, 0.42, 0.05, 48]} />
              <meshStandardMaterial color={C.paper50} roughness={0.7} />
            </mesh>
            <mesh position={[0, 0, 0.03]}>
              <planeGeometry args={[0.48, 0.48]} />
              <meshStandardMaterial map={qr} roughness={0.8} />
            </mesh>
            <mesh ref={ring} position={[0, 0, 0.03]}>
              <torusGeometry args={[0.5, 0.035, 12, 64]} />
              <meshStandardMaterial color={sealColor} roughness={0.5} />
            </mesh>
          </group>
        </group>
      </group>
      <ContactShadows
        position={[0, -1.2, 0]}
        opacity={0.3}
        scale={8}
        blur={2.8}
        far={3}
        color={C.ink}
      />
    </>
  );
}
