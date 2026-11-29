/**
 * Red Team Lab: the copy under attack on an isometric bench. Above the page float the
 * three hidden layers as glass plates (signed QR, question versions, decoys); after a
 * run the ones that survived glow moss and the lost ones go dark and slip off. The tool
 * of the attack stands beside it: a phone, a keyboard or a pen. Words beside the scene
 * say what survived.
 */
import { useEffect, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { IsoStage } from "./iso/IsoStage";
import { Block, BookletStack, Decal, Island, Lamp, Tag } from "./iso/props";
import { labelTexture } from "./iso/textures";

interface Props extends SceneBaseProps {
  attack?: string;
  /** changes on every run so the plates replay */
  phase?: string;
  /** which marks survived (dims the others) */
  survived?: { qr?: boolean; decoy?: boolean; variants?: boolean };
}

const LAYERS: { key: "qr" | "variants" | "decoy"; label: string }[] = [
  { key: "qr", label: "SIGNED QR" },
  { key: "variants", label: "VERSIONS" },
  { key: "decoy", label: "DECOYS" },
];

function Plate({
  i,
  label,
  state,
  still,
  phase,
}: {
  i: number;
  label: string;
  state: "unknown" | "kept" | "lost";
  still?: boolean;
  phase?: string;
}) {
  const ref = useRef<THREE.Group>(null);
  const t = useRef(still ? 10 : 0);
  useEffect(() => {
    if (!still) t.current = 0;
  }, [phase, still]);
  const baseY = 0.3 + i * 0.17;
  useFrame((s, dt) => {
    if (!ref.current) return;
    t.current += still ? 0 : dt;
    const settle = THREE.MathUtils.smoothstep(t.current - i * 0.2, 0, 0.8);
    const bob = still ? 0 : Math.sin(s.clock.getElapsedTime() * 1.2 + i) * 0.015;
    const slip = state === "lost" ? settle : 0;
    ref.current.position.set(
      -slip * (0.95 + i * 0.05),
      baseY + bob - slip * (baseY - 0.07 - i * 0.03),
      -slip * (0.55 - i * 0.35),
    );
    ref.current.rotation.y = slip * 0.25;
  });
  const color = state === "kept" ? C.moss : state === "lost" ? C.ink : C.steel;
  return (
    <group ref={ref} position={[0, baseY, 0]}>
      <mesh castShadow>
        <boxGeometry args={[0.62, 0.02, 0.8]} />
        <meshStandardMaterial
          color={color}
          transparent
          opacity={state === "lost" ? 0.55 : 0.4}
          roughness={0.15}
        />
      </mesh>
      <lineSegments>
        <edgesGeometry args={[new THREE.BoxGeometry(0.62, 0.02, 0.8)]} />
        <lineBasicMaterial color={color} />
      </lineSegments>
      <Decal
        map={labelTexture(label, {
          bg: color === C.steel ? C.paper50 : color,
          fg: color === C.steel ? C.ink : C.paper50,
          w: 360,
        })}
        size={[0.42, 0.11]}
        position={[0.05, 0.012, 0.3]}
        rotation={[-Math.PI / 2, 0, 0]}
      />
    </group>
  );
}

function Tool({ attack }: { attack: string }) {
  if (/retype|paraphrase|dilute|mix/.test(attack))
    return (
      <group position={[0.95, 0.06, 0.55]} rotation={[0, -0.3, 0]}>
        <Block size={[0.7, 0.05, 0.26]} color={C.ink} radius={0.02} />
        {Array.from({ length: 24 }, (_, k) => (
          <Block
            key={k}
            size={[0.045, 0.02, 0.045]}
            position={[-0.29 + (k % 12) * 0.053, 0.05, -0.05 + Math.floor(k / 12) * 0.08]}
            color={C.paper50}
            radius={0.006}
          />
        ))}
      </group>
    );
  if (/handwrite|hindi|answer/.test(attack))
    return (
      <group position={[0.85, 0.12, 0.45]} rotation={[0, -0.7, Math.PI / 2.3]}>
        <mesh castShadow>
          <cylinderGeometry args={[0.03, 0.03, 0.7, 16]} />
          <meshStandardMaterial color={C.steel} />
        </mesh>
        <mesh position={[0, -0.39, 0]} castShadow>
          <coneGeometry args={[0.03, 0.08, 16]} />
          <meshStandardMaterial color={C.ink} />
        </mesh>
      </group>
    );
  // phone photo, screenshot: a phone on a little stand
  return (
    <group position={[1.05, 0.06, 0.55]}>
      <Block size={[0.05, 0.6, 0.05]} color={C.ink} radius={0.01} />
      <group position={[-0.12, 0.66, 0]} rotation={[0, 0, 0.9]}>
        <Block size={[0.32, 0.03, 0.6]} color={C.ink} radius={0.04} />
        <mesh position={[0, -0.002, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <planeGeometry args={[0.27, 0.53]} />
          <meshStandardMaterial color={C.steel} emissive={C.steel} emissiveIntensity={0.25} />
        </mesh>
      </group>
    </group>
  );
}

export default function AttackScene({
  still,
  lowDetail,
  attack = "phone_photo",
  phase,
  survived,
}: Props) {
  const state = (k: "qr" | "variants" | "decoy") =>
    survived ? (survived[k] ? "kept" : "lost") : ("unknown" as const);
  const kept = survived ? LAYERS.filter((l) => survived[l.key]).length : null;
  return (
    <IsoStage size={[3.4, 2.6, 1.6]} centerY={0.55} shadow={!lowDetail}>
      <Island w={3.4} d={2.6} lawn={false} />
      <Block size={[2.8, 0.05, 2.0]} color={C.mist} radius={0.03} />
      <group position={[0.0, 0.05, 0]}>
        <BookletStack count={4} seed={31} />
        {LAYERS.map((l, i) => (
          <Plate
            key={l.key}
            i={i}
            label={l.label}
            state={state(l.key)}
            still={still}
            phase={phase}
          />
        ))}
      </group>
      <Tool attack={attack} />
      {kept !== null && (
        <Tag
          position={[-0.35, 1.75, 0]}
          text={`${kept} of 3 layers held`}
          dark={kept === 0}
          w={1.05}
        />
      )}
      {!lowDetail && <Lamp position={[1.2, 0.05, -0.8]} />}
    </IsoStage>
  );
}
