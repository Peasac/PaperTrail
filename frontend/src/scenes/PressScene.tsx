/**
 * Press packing: a printing press feeds booklets down a conveyor to the packing table,
 * where they are scanned into an open envelope. The stack in the envelope follows the
 * real count (packed of planned); a sealed envelope gets its wax disc. A refused scan
 * flashes the scanner ink. Counts are also written beside the scene.
 */
import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { IsoStage } from "./iso/IsoStage";
import { Block, Decal, Envelope, Island, Lamp, Person, Tag } from "./iso/props";
import { labelTexture, pageTexture } from "./iso/textures";

interface Props extends SceneBaseProps {
  packed?: number;
  planned?: number;
  sealed?: boolean;
  /** the last scan was refused */
  refused?: boolean;
  code?: string;
}

function PrintingPress() {
  return (
    <group position={[-1.7, 0.03, -0.4]}>
      <Block size={[1.0, 0.7, 0.8]} color={C.mist} radius={0.05} />
      <Block size={[1.04, 0.08, 0.84]} position={[0, 0.7, 0]} color={C.umber} radius={0.03} />
      {[-0.25, 0, 0.25].map((x) => (
        <mesh key={x} position={[x, 0.86, 0]} rotation={[Math.PI / 2, 0, 0]} castShadow>
          <cylinderGeometry args={[0.1, 0.1, 0.72, 24]} />
          <meshStandardMaterial
            color={x === 0 ? C.ink : C.steel}
            roughness={0.35}
            metalness={0.3}
          />
        </mesh>
      ))}
      <Block
        size={[0.5, 0.26, 0.04]}
        position={[0.1, 0.22, 0.401]}
        color={C.paper50}
        radius={0.02}
      />
      {[0, 1, 2].map((i) => (
        <mesh key={i} position={[-0.05 + i * 0.12, 0.35, 0.425]}>
          <circleGeometry args={[0.03, 16]} />
          <meshBasicMaterial color={i === 0 ? C.moss : i === 1 ? C.steel : C.ink} />
        </mesh>
      ))}
      <Decal
        map={labelTexture("PRESS 1", { bg: C.ink, fg: C.paper50 })}
        size={[0.36, 0.12]}
        position={[-0.3, 0.55, 0.402]}
      />
    </group>
  );
}

function Conveyor({ still }: { still?: boolean }) {
  const items = useRef<(THREE.Group | null)[]>([]);
  useFrame((s) => {
    const t = still ? 0 : s.clock.getElapsedTime();
    items.current.forEach((g, i) => {
      if (!g) return;
      const u = (((t * 0.18 + i / 4) % 1) + 1) % 1;
      g.position.set(-1.1 + u * 1.9, 0.44, -0.4 + u * 0.9);
    });
  });
  return (
    <group>
      <mesh
        position={[-0.15, 0.41, 0.05]}
        rotation={[0, -Math.atan2(0.9, 1.9), 0]}
        castShadow
        receiveShadow
      >
        <boxGeometry args={[2.15, 0.06, 0.36]} />
        <meshStandardMaterial color={C.ink} roughness={0.6} />
      </mesh>
      {[0, 1, 2, 3].map((i) => (
        <group key={i} ref={(el) => (items.current[i] = el)}>
          <mesh rotation={[-Math.PI / 2, 0, 0.4]} castShadow>
            <boxGeometry args={[0.26, 0.34, 0.03]} />
            <meshStandardMaterial map={pageTexture(i + 11)} roughness={0.9} />
          </mesh>
        </group>
      ))}
      {[-0.9, -0.2, 0.5].map((x, i) => (
        <group key={i} position={[x, 0.03, -0.3 + (x + 0.9) * 0.47]}>
          <Block size={[0.05, 0.35, 0.05]} position={[0, 0, -0.12]} color={C.umber} radius={0.01} />
          <Block size={[0.05, 0.35, 0.05]} position={[0, 0, 0.12]} color={C.umber} radius={0.01} />
        </group>
      ))}
    </group>
  );
}

function Scanner({ refused, still }: { refused?: boolean; still?: boolean }) {
  const beam = useRef<THREE.Mesh>(null);
  useFrame((s) => {
    if (!beam.current) return;
    const k = still ? 0.5 : (Math.sin(s.clock.getElapsedTime() * 6) + 1) / 2;
    (beam.current.material as THREE.MeshBasicMaterial).opacity = 0.25 + k * 0.45;
  });
  return (
    <group position={[0.85, 0.47, 0.55]}>
      <Block size={[0.08, 0.36, 0.08]} color={C.ink} radius={0.02} />
      <Block
        size={[0.26, 0.08, 0.14]}
        position={[-0.08, 0.34, 0]}
        color={refused ? C.ink : C.umber}
        radius={0.03}
      />
      <mesh ref={beam} position={[-0.14, 0.17, 0]} rotation={[0, 0, 0.35]}>
        <coneGeometry args={[0.1, 0.34, 4, 1, true]} />
        <meshBasicMaterial
          color={refused ? C.ink : C.moss}
          transparent
          opacity={0.5}
          side={THREE.DoubleSide}
        />
      </mesh>
    </group>
  );
}

export default function PressScene({
  still,
  lowDetail,
  packed = 12,
  planned = 30,
  sealed = false,
  refused = false,
  code = "E-R01",
}: Props) {
  const inside = Math.round((Math.min(packed, planned) / Math.max(planned, 1)) * 10);
  return (
    <IsoStage size={[4.2, 2.9, 1.3]} centerY={0.4} shadow={!lowDetail}>
      <Island w={4.2} d={2.9} />
      <PrintingPress />
      <Conveyor still={still} />
      {/* packing table */}
      <group position={[1.15, 0.03, 0.85]}>
        <Block size={[1.4, 0.04, 0.8]} position={[0, 0.42, 0]} color={C.umber} radius={0.015} />
        {[-0.62, 0.62].map((x) =>
          [-0.34, 0.34].map((z) => (
            <Block
              key={`${x}${z}`}
              size={[0.04, 0.42, 0.04]}
              position={[x, 0, z]}
              color={C.ink}
              radius={0.01}
            />
          )),
        )}
        <group position={[0.1, 0.46, 0.05]} scale={1.5}>
          <Envelope code={code} state={sealed ? "sealed" : "open"} />
          {Array.from({ length: sealed ? 0 : inside }, (_, i) => (
            <Block
              key={i}
              size={[0.36, 0.012, 0.26]}
              position={[0, 0.052 + i * 0.014, -0.02]}
              color={i % 2 ? C.paper50 : C.paper}
              radius={0.004}
            />
          ))}
        </group>
      </group>
      <Scanner refused={refused} still={still} />
      <Person position={[1.15, 0.03, 1.38]} rotation={Math.PI} tone={C.moss} seated={false} />
      <Tag
        position={[1.25, 1.3, 0.85]}
        text={sealed ? `${code} sealed` : refused ? "Refused" : `${packed} of ${planned} in`}
        dark={sealed || refused}
        w={sealed ? 0.95 : 0.8}
      />
      {!lowDetail && (
        <>
          <Lamp position={[-1.85, 0.03, 1.1]} />
          {[0, 1, 2].map((i) => (
            <Envelope
              key={i}
              position={[-0.9, 0.03 + i * 0.055, 0.95]}
              rotation={0.2}
              code={`E-44${70 + i}`}
              state="sealed"
            />
          ))}
          <Decal
            map={labelTexture("SEALED", { bg: C.paper50, fg: C.ink })}
            size={[0.4, 0.13]}
            position={[-0.9, 0.032, 1.3]}
            rotation={[-Math.PI / 2, 0, 0]}
          />
        </>
      )}
    </IsoStage>
  );
}
