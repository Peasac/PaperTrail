/**
 * Red Team Lab: the insider copy (a sheet with text lines, a QR corner and a decoy
 * mark) deforms as the chosen attack is applied: warped and blurred for a photo,
 * crumpled for handwriting, lines shuffled for paraphrase, buried among other sheets
 * for dilution, two sheets interleaved for a mix. What survived is listed in text.
 */
import { useMemo, useRef, type MutableRefObject } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

interface Props extends SceneBaseProps {
  attack?: string;
  /** changes on every run so the deformation replays */
  phase?: string;
  /** which marks survived (dims the others) */
  survived?: { qr?: boolean; decoy?: boolean; variants?: boolean };
}

const W = 2.1;
const H = 2.8;

function Sheet({
  attack,
  prog,
  still,
  offset = 0,
  tint = C.paper50,
}: {
  attack: string;
  prog: MutableRefObject<number>;
  still?: boolean;
  offset?: number;
  tint?: string;
}) {
  const geo = useMemo(() => new THREE.PlaneGeometry(W, H, 24, 32), []);
  const base = useMemo(
    () => Float32Array.from(geo.attributes.position!.array as ArrayLike<number>),
    [geo],
  );
  useFrame((state) => {
    const pos = geo.attributes.position as THREE.BufferAttribute;
    const e = still ? 1 : Math.min(1, prog.current);
    const t = state.clock.getElapsedTime();
    for (let i = 0; i < pos.count; i++) {
      const x = base[i * 3]!;
      const y = base[i * 3 + 1]!;
      let z = 0;
      if (attack === "phone_photo") z = e * (0.12 * Math.sin((x / W) * Math.PI) + 0.08 * (y / H));
      if (attack === "handwrite")
        z = e * 0.09 * (Math.sin(x * 7.1 + y * 3.3) + Math.cos(x * 4.7 - y * 6.1)) * 0.6;
      if (attack === "screenshot") z = 0;
      if (attack === "mix") z = e * 0.04 * Math.sin(y * 5 + offset);
      if (!still && attack === "handwrite") z += Math.sin(t + x * 2) * 0.004;
      pos.setXYZ(i, x, y, z);
    }
    pos.needsUpdate = true;
    geo.computeVertexNormals();
  });
  return (
    <mesh geometry={geo}>
      <meshStandardMaterial color={tint} roughness={0.95} side={THREE.DoubleSide} />
    </mesh>
  );
}

export default function AttackScene({ still, lowDetail, attack = "none", phase, survived }: Props) {
  useFitCamera(W + 1.4, H + 0.6, 0.4, 1.08);
  const start = useRef<{ key: string; t: number | null }>({ key: "", t: null });
  const key = `${attack}|${phase}`;
  if (start.current.key !== key) start.current = { key, t: null };
  const group = useRef<THREE.Group>(null);
  const lines = useRef<(THREE.Mesh | null)[]>([]);
  const extras = useRef<(THREE.Group | null)[]>([]);
  const progress = useRef(0);
  const one = useRef(1);
  const nLines = 11;
  const order = useMemo(
    () =>
      Array.from({ length: nLines }, (_, i) => i).sort(() =>
        attack === "paraphrase" ? Math.random() - 0.5 : 0,
      ),
    // a new run (phase) reshuffles the lines
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [attack, phase],
  );

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (start.current.t === null) start.current.t = t;
    const p = still ? 2 : (t - start.current.t) / 1.4;
    progress.current = p;
    const e = Math.min(1, p);
    const ease = e * e * (3 - 2 * e);
    if (group.current) {
      const g = group.current;
      g.rotation.set(0, still ? 0.2 : Math.sin(t * 0.3) * 0.15 + 0.15, 0);
      if (attack === "phone_photo") g.rotation.set(-0.35 * ease, 0.3 * ease, 0.08 * ease);
      if (attack === "screenshot") g.scale.setScalar(1 - 0.22 * ease);
      else g.scale.setScalar(1);
    }
    lines.current.forEach((m, i) => {
      if (!m) return;
      const mat = m.material as THREE.MeshStandardMaterial;
      const slot = order[i]!;
      const y0 = H / 2 - 0.45 - i * 0.2;
      const y1 = H / 2 - 0.45 - slot * 0.2;
      m.position.y = y0 + (y1 - y0) * ease;
      let sx = 1;
      if (attack === "answer_key") sx = 1 - 0.85 * ease;
      if (attack === "handwrite" && i % 3 === 2) mat.opacity = 0.35 * (1 - ease) + 0.05;
      else mat.opacity = 0.55;
      m.scale.x = sx;
      m.position.z = attack === "handwrite" ? 0.13 : attack === "phone_photo" ? 0.1 : 0.012;
    });
    extras.current.forEach((g, i) => {
      if (!g) return;
      const k = Math.min(1, Math.max(0, p - 0.2 - i * 0.05));
      const ang = (i / Math.max(extras.current.length, 1)) * Math.PI * 2;
      g.position.set(Math.cos(ang) * 1.9 * k, Math.sin(ang) * 1.3 * k, -0.4 - i * 0.02);
      g.visible = k > 0;
    });
  });

  const marks = survived ?? {};
  const showExtras = attack === "dilute" ? (lowDetail ? 6 : 10) : 0;
  return (
    <>
      <ambientLight intensity={0.85} />
      <hemisphereLight args={[C.paper, C.umber, 0.35]} />
      <directionalLight position={[2, 4, 5]} intensity={1.3} />
      <group ref={group}>
        <Sheet attack={attack} prog={progress} still={still} />
        {Array.from({ length: nLines }, (_, i) => (
          <mesh
            key={i}
            ref={(el) => (lines.current[i] = el)}
            position={[-0.15 + ((i * 37) % 5) * 0.03, H / 2 - 0.45 - i * 0.2, 0.012]}
          >
            <planeGeometry args={[1.5 - ((i * 13) % 4) * 0.12, 0.055]} />
            <meshStandardMaterial color={C.umber} transparent opacity={0.55} />
          </mesh>
        ))}
        {/* QR corner (booklets) and a decoy mark */}
        <mesh position={[W / 2 - 0.3, H / 2 - 0.3, 0.013]}>
          <planeGeometry args={[0.36, 0.36]} />
          <meshStandardMaterial
            color={C.ink}
            transparent
            opacity={
              marks.qr === false || attack === "retype" || attack === "handwrite" ? 0.12 : 0.9
            }
          />
        </mesh>
        <mesh position={[-W / 2 + 0.3, -H / 2 + 0.45, 0.013]} rotation={[0, 0, Math.PI / 4]}>
          <planeGeometry args={[0.18, 0.18]} />
          <meshStandardMaterial color={marks.decoy === false ? C.mist : C.ink} />
        </mesh>
        {attack === "mix" && (
          <group position={[0.5, -0.25, -0.12]} rotation={[0, 0, -0.08]}>
            <Sheet attack="mix" prog={one} still={still} offset={2} tint={C.mist} />
          </group>
        )}
      </group>
      {Array.from({ length: showExtras }, (_, i) => (
        <group key={i} ref={(el) => (extras.current[i] = el)} scale={0.45} visible={false}>
          <mesh>
            <planeGeometry args={[W, H]} />
            <meshStandardMaterial color={i % 2 ? C.mist : C.paper50} side={THREE.DoubleSide} />
          </mesh>
        </group>
      ))}
      <ContactShadows
        position={[0, -H / 2 - 0.3, 0]}
        opacity={0.25}
        scale={7}
        blur={2.6}
        far={3}
        color={C.ink}
      />
    </>
  );
}
