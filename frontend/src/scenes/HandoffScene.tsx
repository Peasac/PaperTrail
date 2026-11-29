/**
 * Handoff receipts: three desks on an isometric floor (setter, translator, approver).
 * A sealed folder travels from desk to desk; each arrival prints a receipt slip.
 * Counts come from the page (received per step, waiting) and are also written beside it.
 */
import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { IsoStage } from "./iso/IsoStage";
import { Block, Decal, Desk, Island, Person, Sheet, Tag, Tree } from "./iso/props";
import { labelTexture, sealTexture } from "./iso/textures";

interface Props extends SceneBaseProps {
  total?: number;
  toTranslator?: number;
  toApprover?: number;
  waiting?: number;
}

const DESKS: { x: number; z: number; label: string; tone: string }[] = [
  { x: -1.9, z: 0.55, label: "Setter", tone: C.umber },
  { x: 0, z: -0.15, label: "Translator", tone: C.umber },
  { x: 1.9, z: -0.85, label: "Approver", tone: C.ink },
];

function Folder() {
  return (
    <group>
      <Block size={[0.34, 0.05, 0.26]} color={C.steel} radius={0.012} />
      <Decal
        map={sealTexture("PHY-B20")}
        size={[0.2, 0.125]}
        position={[0, 0.052, 0]}
        rotation={[-Math.PI / 2, 0, 0]}
      />
    </group>
  );
}

function Traveller({ still }: { still?: boolean }) {
  const ref = useRef<THREE.Group>(null);
  useFrame((s) => {
    if (!ref.current) return;
    const t = still ? 0.62 : (s.clock.getElapsedTime() / 5) % 2; // two legs, 2.5 s each
    const leg = Math.min(1, Math.floor(t));
    const u = t - leg;
    const e = u < 0.15 ? 0 : u > 0.85 ? 1 : (u - 0.15) / 0.7;
    const ease = e * e * (3 - 2 * e);
    const a = DESKS[leg]!;
    const b = DESKS[leg + 1]!;
    ref.current.position.set(
      a.x + (b.x - a.x) * ease,
      0.5 + Math.sin(ease * Math.PI) * 0.45,
      a.z + (b.z - a.z) * ease,
    );
    ref.current.rotation.y = Math.sin(ease * Math.PI) * 0.4;
  });
  return (
    <group ref={ref}>
      <Folder />
    </group>
  );
}

export default function HandoffScene({
  still,
  lowDetail,
  total = 20,
  toTranslator = 20,
  toApprover = 19,
  waiting = 1,
}: Props) {
  const counts = [
    `${total} written`,
    `${toTranslator} received`,
    waiting ? `${toApprover} in · ${waiting} waiting` : `${toApprover} received`,
  ];
  return (
    <IsoStage size={[5.4, 3.4, 1.4]} centerY={0.35} shadow={!lowDetail}>
      <Island w={5.4} d={3.4} />
      {/* the path the folders take, drawn on the floor */}
      {[0, 1].map((i) => {
        const a = DESKS[i]!;
        const b = DESKS[i + 1]!;
        const len = Math.hypot(b.x - a.x, b.z - a.z);
        return (
          <mesh
            key={i}
            position={[(a.x + b.x) / 2, 0.032, (a.z + b.z) / 2 + 0.38]}
            rotation={[-Math.PI / 2, 0, -Math.atan2(b.z - a.z, b.x - a.x)]}
          >
            <planeGeometry args={[len, 0.05]} />
            <meshBasicMaterial color={C.steel} />
          </mesh>
        );
      })}
      {DESKS.map((d, i) => (
        <group key={d.label} position={[d.x, 0.03, d.z]}>
          <Desk tone={d.tone}>
            <Sheet
              position={[-0.12, 0.004, 0.02]}
              rotation={[-Math.PI / 2, 0, 0.2]}
              seed={i + 3}
              scale={0.6}
            />
            {i > 0 && (
              <Block
                size={[0.12, 0.004, 0.16]}
                position={[0.16, 0, 0.12]}
                color={C.paper50}
                radius={0.002}
              />
            )}
          </Desk>
          <Person position={[0, 0, -0.42]} tone={i === 2 ? C.ink : i === 1 ? C.steel : C.moss} />
          <Tag
            position={[0, 1.45, -0.1]}
            text={`${d.label} · ${counts[i]!}`}
            dark={i === 2 && waiting > 0}
            w={i === 2 && waiting ? 1.55 : 1.25}
          />
        </group>
      ))}
      <Traveller still={still} />
      {!lowDetail && (
        <>
          <Tree position={[-2.25, 0, -1.2]} />
          <Tree position={[2.3, 0, 1.15]} scale={0.8} />
          <Block
            size={[0.5, 0.5, 0.3]}
            position={[-0.3, 0.03, -1.3]}
            color={C.mist}
            radius={0.03}
          />
          <Decal
            map={labelTexture("SAFE", { bg: C.ink, fg: C.paper50 })}
            size={[0.24, 0.08]}
            position={[-0.3, 0.34, -1.148]}
          />
        </>
      )}
    </IsoStage>
  );
}
