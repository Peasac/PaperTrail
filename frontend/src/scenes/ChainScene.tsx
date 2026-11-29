/**
 * Ledger Explorer: the hash chain as engraved blocks on an isometric quay, linked by
 * steel chain links, ending at the outside witness. Blocks from the first bad one on
 * turn ink, crack and drop out of line. The verify result is also written beside it.
 */
import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { IsoStage } from "./iso/IsoStage";
import { Block, Decal, Island, Lamp, Tag, Tree } from "./iso/props";
import { hashTexture, labelTexture } from "./iso/textures";

interface Props extends SceneBaseProps {
  count?: number;
  /** index (0-based, within the shown blocks) of the first bad block, or null */
  badIndex?: number | null;
  /** seq of the first shown block, for the engraving */
  from?: number;
}

const STEP = 0.78;

function LedgerBlock({
  i,
  seq,
  bad,
  first,
  still,
}: {
  i: number;
  seq: number;
  bad: boolean;
  first: boolean;
  still?: boolean;
}) {
  const ref = useRef<THREE.Group>(null);
  useFrame((s) => {
    if (!ref.current) return;
    const t = s.clock.getElapsedTime();
    ref.current.position.y = still ? 0.04 : 0.04 + (bad ? 0 : Math.sin(t * 1.4 + i * 0.6) * 0.012);
    if (bad && first) ref.current.rotation.z = still ? 0.12 : 0.12 + Math.sin(t * 3) * 0.02;
  });
  const tex = hashTexture(seq, bad);
  return (
    <group ref={ref} position={[0, 0.04, 0]} rotation={[0, 0, bad ? 0.06 : 0]}>
      <Block size={[0.5, 0.5, 0.5]} color={bad ? C.ink : C.paper50} radius={0.05} />
      <Decal map={tex} size={[0.44, 0.44]} position={[0, 0.25, 0.252]} />
      <Decal
        map={tex}
        size={[0.44, 0.44]}
        position={[0.252, 0.25, 0]}
        rotation={[0, Math.PI / 2, 0]}
      />
      <Decal
        map={tex}
        size={[0.44, 0.44]}
        position={[0, 0.502, 0]}
        rotation={[-Math.PI / 2, 0, 0]}
      />
    </group>
  );
}

function Link({ broken }: { broken: boolean }) {
  return (
    <group position={[STEP / 2, 0.29, 0]}>
      {[-0.07, 0.07].map((x, k) => (
        <mesh
          key={x}
          position={[x, broken && k ? -0.12 : 0, 0]}
          rotation={[0, k ? Math.PI / 2 : 0, broken && k ? 0.8 : 0]}
          castShadow
        >
          <torusGeometry args={[0.07, 0.018, 8, 24]} />
          <meshStandardMaterial
            color={broken ? C.umber : C.steel}
            roughness={0.35}
            metalness={0.4}
          />
        </mesh>
      ))}
    </group>
  );
}

function Witness({ position }: { position: [number, number, number] }) {
  return (
    <group position={position}>
      <Block size={[0.62, 0.9, 0.62]} color={C.mist} radius={0.05} />
      <Block size={[0.7, 0.06, 0.7]} position={[0, 0.9, 0]} color={C.ink} radius={0.02} />
      <Block size={[0.04, 0.4, 0.04]} position={[0, 0.96, 0]} color={C.ink} radius={0.01} />
      <mesh position={[0, 1.4, 0]}>
        <sphereGeometry args={[0.06, 16, 16]} />
        <meshStandardMaterial color={C.moss} emissive={C.moss} emissiveIntensity={0.4} />
      </mesh>
      <Decal
        map={labelTexture("WITNESS", { bg: C.ink, fg: C.paper50, w: 340 })}
        size={[0.5, 0.14]}
        position={[0, 0.6, 0.312]}
      />
      <Block size={[0.22, 0.32, 0.03]} position={[0, 0, 0.31]} color={C.umber} radius={0.01} />
    </group>
  );
}

export default function ChainScene({
  still,
  lowDetail,
  count = 7,
  badIndex = null,
  from = 1,
}: Props) {
  const n = Math.max(1, Math.min(count, lowDetail ? 5 : 7));
  const len = n * STEP + 1.2;
  return (
    <IsoStage size={[len + 0.6, 2.4, 1.5]} centerY={0.3} shadow={!lowDetail}>
      <Island w={len + 0.6} d={2.4} />
      <group position={[-len / 2 + 0.55, 0.03, 0.15]}>
        {Array.from({ length: n }, (_, i) => {
          const bad = badIndex !== null && i >= badIndex;
          return (
            <group
              key={i}
              position={[i * STEP, bad ? -0.02 : 0, bad ? 0.12 * (i - (badIndex ?? 0) + 1) : 0]}
            >
              <LedgerBlock i={i} seq={from + i} bad={bad} first={i === badIndex} still={still} />
              {i < n - 1 && <Link broken={badIndex !== null && i === badIndex - 1} />}
            </group>
          );
        })}
      </group>
      <Witness position={[len / 2 - 0.15, 0.03, -0.45]} />
      <Tag
        position={[0, 1.4, 0]}
        text={badIndex === null ? "Chain verified" : `Broken at #${from + badIndex}`}
        dark={badIndex !== null}
        w={badIndex === null ? 0.95 : 1.0}
      />
      {!lowDetail && (
        <>
          <Tree position={[-len / 2 + 0.3, 0, -0.75]} />
          <Tree position={[len / 2 - 0.9, 0, 0.85]} scale={0.8} />
          <Lamp position={[0.4, 0.03, -0.8]} />
        </>
      )}
    </IsoStage>
  );
}
