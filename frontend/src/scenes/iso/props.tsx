/**
 * Isometric props for the custody world, built from bevelled boxes so they read as
 * small crafted objects, not primitives. Palette only (materials.ts). Every prop sits
 * on y = 0 at its origin and casts shadows.
 */
import { useMemo, type ReactNode } from "react";
import { RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { C } from "../materials";
import { labelTexture, pageTexture, sealTexture, windowsTexture } from "./textures";

type V3 = [number, number, number];

export function Mat({
  color,
  rough = 0.85,
  metal = 0,
}: {
  color: string;
  rough?: number;
  metal?: number;
}) {
  return <meshStandardMaterial color={color} roughness={rough} metalness={metal} />;
}

/** A bevelled block, the brick everything is made of. */
export function Block({
  size,
  position = [0, 0, 0],
  color,
  radius = 0.04,
  rotation,
  children,
}: {
  size: V3;
  position?: V3;
  color: string;
  radius?: number;
  rotation?: V3;
  children?: ReactNode;
}) {
  return (
    <RoundedBox
      args={size}
      radius={Math.min(radius, ...size.map((s) => s / 2 - 0.001))}
      smoothness={3}
      position={[position[0], position[1] + size[1] / 2, position[2]]}
      rotation={rotation}
      castShadow
      receiveShadow
    >
      <Mat color={color} />
      {children}
    </RoundedBox>
  );
}

/** A flat textured face, placed slightly off a surface (labels, pages, windows). */
export function Decal({
  map,
  size,
  position,
  rotation = [0, 0, 0],
}: {
  map: THREE.Texture;
  size: [number, number];
  position: V3;
  rotation?: V3;
}) {
  return (
    <mesh position={position} rotation={rotation} receiveShadow>
      <planeGeometry args={size} />
      <meshStandardMaterial map={map} roughness={0.9} />
    </mesh>
  );
}

/* ------------------------------------------------------------------ ground */

/** A raised island slab: paper top, umber edge, a soft moss lawn inset. */
export function Island({ w, d, lawn = true }: { w: number; d: number; lawn?: boolean }) {
  return (
    <group>
      <Block size={[w, 0.22, d]} position={[0, -0.22, 0]} color={C.paper} radius={0.12} />
      <Block
        size={[w - 0.08, 0.12, d - 0.08]}
        position={[0, -0.36, 0]}
        color={C.umber}
        radius={0.08}
      />
      {lawn && (
        <Block size={[w - 0.5, 0.03, d - 0.5]} position={[0, 0, 0]} color={C.mist} radius={0.1} />
      )}
    </group>
  );
}

/** A road between two points on the ground, with centre dashes. */
export function Road({
  from,
  to,
  width = 0.34,
}: {
  from: [number, number];
  to: [number, number];
  width?: number;
}) {
  const { len, angle, mid } = useMemo(() => {
    const dx = to[0] - from[0];
    const dz = to[1] - from[1];
    return {
      len: Math.hypot(dx, dz),
      angle: Math.atan2(dx, dz),
      mid: [(from[0] + to[0]) / 2, (from[1] + to[1]) / 2] as [number, number],
    };
  }, [from, to]);
  const dashes = Math.max(1, Math.floor(len / 0.36));
  return (
    <group position={[mid[0], 0.036, mid[1]]} rotation={[0, angle, 0]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[width, len]} />
        <meshStandardMaterial color={C.umber} roughness={0.95} />
      </mesh>
      {Array.from({ length: dashes }, (_, i) => (
        <mesh
          key={i}
          rotation={[-Math.PI / 2, 0, 0]}
          position={[0, 0.004, -len / 2 + (i + 0.5) * (len / dashes)]}
        >
          <planeGeometry args={[0.03, 0.14]} />
          <meshBasicMaterial color={C.paper50} />
        </mesh>
      ))}
    </group>
  );
}

export function Tree({ position, scale = 1 }: { position: V3; scale?: number }) {
  return (
    <group position={position} scale={scale}>
      <Block size={[0.06, 0.18, 0.06]} color={C.umber} radius={0.02} />
      <mesh position={[0, 0.32, 0]} castShadow>
        <icosahedronGeometry args={[0.17, 1]} />
        <meshStandardMaterial color={C.moss} roughness={0.9} flatShading />
      </mesh>
      <mesh position={[0.06, 0.45, -0.03]} castShadow>
        <icosahedronGeometry args={[0.11, 1]} />
        <meshStandardMaterial color={C.moss} roughness={0.9} flatShading />
      </mesh>
    </group>
  );
}

export function Lamp({ position }: { position: V3 }) {
  return (
    <group position={position}>
      <Block size={[0.03, 0.42, 0.03]} color={C.ink} radius={0.01} />
      <Block size={[0.12, 0.03, 0.05]} position={[0.045, 0.42, 0]} color={C.ink} radius={0.01} />
      <mesh position={[0.09, 0.4, 0]}>
        <sphereGeometry args={[0.025, 12, 12]} />
        <meshBasicMaterial color={C.paper50} />
      </mesh>
    </group>
  );
}

/* ------------------------------------------------------------------ buildings */

/** The press: a saw-tooth roofed print hall with a chimney and a loading door. */
export function PressHall({
  position = [0, 0, 0] as V3,
  label = "PRESS",
}: {
  position?: V3;
  label?: string;
}) {
  const win = windowsTexture(5, 2, 11);
  return (
    <group position={position}>
      <Block size={[1.3, 0.62, 0.9]} color={C.paper50} radius={0.05} />
      {[-0.45, 0, 0.45].map((x) => (
        <group key={x} position={[x, 0.62, 0]}>
          <mesh rotation={[0, 0, 0]} castShadow position={[0, 0.12, 0]}>
            <boxGeometry args={[0.4, 0.02, 0.92]} />
            <Mat color={C.umber} />
          </mesh>
          <mesh position={[0.13, 0.12, 0]} rotation={[0, 0, Math.PI / 5]} castShadow>
            <boxGeometry args={[0.32, 0.03, 0.92]} />
            <Mat color={C.ink} />
          </mesh>
          <mesh position={[-0.1, 0.1, 0]} castShadow>
            <boxGeometry args={[0.03, 0.22, 0.9]} />
            <Mat color={C.steel} rough={0.4} />
          </mesh>
        </group>
      ))}
      <Block size={[0.14, 0.7, 0.14]} position={[0.5, 0.62, -0.3]} color={C.umber} radius={0.03} />
      <Block size={[0.18, 0.04, 0.18]} position={[0.5, 1.32, -0.3]} color={C.ink} radius={0.015} />
      <Decal map={win} size={[1.1, 0.3]} position={[0, 0.38, 0.451]} />
      <Block size={[0.34, 0.36, 0.04]} position={[-0.38, 0, 0.45]} color={C.umber} radius={0.015} />
      <Decal
        map={labelTexture(label, { bg: C.ink, fg: C.paper50 })}
        size={[0.5, 0.17]}
        position={[0.32, 0.18, 0.453]}
      />
    </group>
  );
}

/** The warehouse: a vaulted roof over roller doors. */
export function Warehouse({
  position = [0, 0, 0] as V3,
  label = "WH-1",
}: {
  position?: V3;
  label?: string;
}) {
  const shape = useMemo(() => {
    const s = new THREE.Shape();
    s.moveTo(-0.7, 0);
    s.quadraticCurveTo(0, 0.5, 0.7, 0);
    s.lineTo(-0.7, 0);
    return s;
  }, []);
  return (
    <group position={position}>
      <Block size={[1.4, 0.5, 1.0]} color={C.mist} radius={0.04} />
      <mesh position={[0, 0.5, -0.5]} castShadow>
        <extrudeGeometry args={[shape, { depth: 1.0, bevelEnabled: false, curveSegments: 16 }]} />
        <Mat color={C.steel} rough={0.55} />
      </mesh>
      {[-0.42, 0, 0.42].map((x) => (
        <group key={x}>
          <Block size={[0.32, 0.36, 0.03]} position={[x, 0, 0.5]} color={C.paper50} radius={0.01} />
          {[0.07, 0.14, 0.21, 0.28].map((y) => (
            <mesh key={y} position={[x, y, 0.517]}>
              <planeGeometry args={[0.3, 0.012]} />
              <meshBasicMaterial color={C.umber} />
            </mesh>
          ))}
        </group>
      ))}
      <Decal
        map={labelTexture(label, { bg: C.ink, fg: C.paper50 })}
        size={[0.36, 0.12]}
        position={[0, 0.43, 0.505]}
      />
    </group>
  );
}

/** An exam centre: a two-storey school with steps, a clock and a flag. */
export function ExamCentre({
  position = [0, 0, 0] as V3,
  label = "C212",
  alert = false,
}: {
  position?: V3;
  label?: string;
  alert?: boolean;
}) {
  const win = windowsTexture(4, 2, label.length * 7);
  return (
    <group position={position}>
      <Block size={[1.0, 0.72, 0.7]} color={C.paper50} radius={0.04} />
      <Block
        size={[1.08, 0.06, 0.78]}
        position={[0, 0.72, 0]}
        color={alert ? C.ink : C.umber}
        radius={0.02}
      />
      <Block size={[0.34, 0.26, 0.74]} position={[0, 0.78, 0]} color={C.paper} radius={0.03} />
      <mesh position={[0, 0.94, 0.372]}>
        <circleGeometry args={[0.07, 24]} />
        <meshStandardMaterial color={C.paper50} />
      </mesh>
      <mesh position={[0, 0.94, 0.373]} rotation={[0, 0, 0.7]}>
        <planeGeometry args={[0.012, 0.06]} />
        <meshBasicMaterial color={C.ink} />
      </mesh>
      <Decal map={win} size={[0.86, 0.46]} position={[0, 0.34, 0.351]} />
      <Block size={[0.26, 0.05, 0.12]} position={[0, 0, 0.41]} color={C.mist} radius={0.01} />
      <Block size={[0.2, 0.2, 0.02]} position={[0, 0, 0.355]} color={C.umber} radius={0.01} />
      <Block size={[0.015, 0.6, 0.015]} position={[0.42, 0.72, 0.2]} color={C.ink} radius={0.005} />
      <mesh position={[0.48, 1.26, 0.2]} castShadow>
        <boxGeometry args={[0.12, 0.07, 0.005]} />
        <Mat color={alert ? C.ink : C.moss} />
      </mesh>
      <Decal
        map={labelTexture(label, { bg: C.ink, fg: C.paper50 })}
        size={[0.3, 0.1]}
        position={[-0.3, 0.64, 0.352]}
      />
    </group>
  );
}

/* ------------------------------------------------------------------ things that move */

/** A delivery van, facing +z. */
export function Van({
  position = [0, 0, 0] as V3,
  rotation = 0,
  alert = false,
}: {
  position?: V3;
  rotation?: number;
  alert?: boolean;
}) {
  return (
    <group position={position} rotation={[0, rotation, 0]}>
      <Block size={[0.3, 0.26, 0.42]} position={[0, 0.06, -0.06]} color={C.paper50} radius={0.04} />
      <Block
        size={[0.3, 0.2, 0.18]}
        position={[0, 0.06, 0.22]}
        color={alert ? C.ink : C.steel}
        radius={0.04}
      />
      <mesh position={[0, 0.2, 0.312]} rotation={[-0.25, 0, 0]}>
        <planeGeometry args={[0.24, 0.08]} />
        <meshStandardMaterial color={C.ink} roughness={0.2} metalness={0.2} />
      </mesh>
      <mesh position={[0.151, 0.18, 0.2]} rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[0.1, 0.07]} />
        <meshStandardMaterial color={C.ink} roughness={0.2} />
      </mesh>
      <mesh position={[0.151, 0.18, -0.06]} rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[0.3, 0.1]} />
        <meshStandardMaterial map={labelTexture("SEALED", { bg: C.ink, fg: C.paper50 })} />
      </mesh>
      {[-0.14, 0.2].map((z) =>
        [-0.155, 0.155].map((x) => (
          <mesh key={`${x}${z}`} position={[x, 0.055, z]} rotation={[0, 0, Math.PI / 2]} castShadow>
            <cylinderGeometry args={[0.055, 0.055, 0.04, 16]} />
            <Mat color={C.ink} />
          </mesh>
        )),
      )}
      <Block
        size={[0.08, 0.025, 0.04]}
        position={[0, 0.32, 0.18]}
        color={alert ? C.ink : C.moss}
        radius={0.01}
      />
    </group>
  );
}

/** A sealed container crate with straps and its code. */
export function Crate({
  position = [0, 0, 0] as V3,
  code = "C-01",
  tone = C.umber,
  s = 1,
}: {
  position?: V3;
  code?: string;
  tone?: string;
  s?: number;
}) {
  return (
    <group position={position} scale={s}>
      <Block size={[0.34, 0.24, 0.26]} color={tone} radius={0.03} />
      <Block size={[0.36, 0.035, 0.28]} position={[0, 0.06, 0]} color={C.ink} radius={0.01} />
      <Block size={[0.36, 0.035, 0.28]} position={[0, 0.16, 0]} color={C.ink} radius={0.01} />
      <Decal map={sealTexture(code)} size={[0.2, 0.125]} position={[0, 0.12, 0.132]} />
    </group>
  );
}

/** A sealed envelope lying flat, with a wax disc and its QR label. */
export function Envelope({
  position = [0, 0, 0] as V3,
  rotation = 0,
  code = "E-4471",
  state = "sealed",
}: {
  position?: V3;
  rotation?: number;
  code?: string;
  state?: "sealed" | "open" | "alert";
}) {
  const body = state === "alert" ? C.ink : C.paper50;
  return (
    <group position={position} rotation={[0, rotation, 0]}>
      <Block size={[0.5, 0.05, 0.34]} color={body} radius={0.015} />
      <mesh position={[0, 0.052, -0.04]} rotation={[-Math.PI / 2, 0, 0]}>
        <shapeGeometry
          args={[
            (() => {
              const s = new THREE.Shape();
              s.moveTo(-0.24, 0.16);
              s.lineTo(0.24, 0.16);
              s.lineTo(0, state === "open" ? 0.24 : -0.04);
              s.closePath();
              return s;
            })(),
          ]}
        />
        <meshStandardMaterial
          color={state === "alert" ? C.umber : C.paper}
          roughness={0.9}
          side={THREE.DoubleSide}
        />
      </mesh>
      {state !== "open" && (
        <mesh position={[0, 0.06, 0.0]} castShadow>
          <cylinderGeometry args={[0.04, 0.04, 0.015, 20]} />
          <Mat color={state === "alert" ? C.paper50 : C.ink} rough={0.5} />
        </mesh>
      )}
      <Decal
        map={sealTexture(code, state === "alert")}
        size={[0.2, 0.125]}
        position={[0.12, 0.053, 0.1]}
        rotation={[-Math.PI / 2, 0, 0]}
      />
    </group>
  );
}

/** A question paper sheet or booklet, slightly curled on its long edge. */
export function Sheet({
  position = [0, 0, 0] as V3,
  rotation = [0, 0, 0] as V3,
  seed = 1,
  scale = 1,
  tint = C.paper50,
}: {
  position?: V3;
  rotation?: V3;
  seed?: number;
  scale?: number;
  tint?: string;
}) {
  const geo = useMemo(() => {
    const g = new THREE.PlaneGeometry(0.42, 0.56, 8, 1);
    const pos = g.attributes.position!;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      pos.setZ(i, Math.pow(Math.abs(x) / 0.21, 3) * 0.02);
    }
    g.computeVertexNormals();
    return g;
  }, []);
  return (
    <mesh
      geometry={geo}
      position={position}
      rotation={rotation}
      scale={scale}
      castShadow
      receiveShadow
    >
      <meshStandardMaterial
        map={pageTexture(seed, tint)}
        roughness={0.95}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

/** A stack of booklets with the top one printed. */
export function BookletStack({
  position = [0, 0, 0] as V3,
  count = 6,
  seed = 1,
}: {
  position?: V3;
  count?: number;
  seed?: number;
}) {
  return (
    <group position={position}>
      {Array.from({ length: count }, (_, i) => (
        <Block
          key={i}
          size={[0.42, 0.028, 0.56]}
          position={[Math.sin(i * 2.3) * 0.01, i * 0.03, Math.cos(i * 1.7) * 0.01]}
          rotation={[0, Math.sin(i) * 0.04, 0]}
          color={i % 2 ? C.paper50 : C.paper}
          radius={0.008}
        />
      ))}
      <Sheet position={[0, count * 0.03 + 0.004, 0]} rotation={[-Math.PI / 2, 0, 0]} seed={seed} />
    </group>
  );
}

/** A desk with a lamp, used for setters, translators and approvers. */
export function Desk({
  position = [0, 0, 0] as V3,
  rotation = 0,
  tone = C.umber,
  children,
}: {
  position?: V3;
  rotation?: number;
  tone?: string;
  children?: ReactNode;
}) {
  return (
    <group position={position} rotation={[0, rotation, 0]}>
      <Block size={[0.9, 0.04, 0.5]} position={[0, 0.4, 0]} color={tone} radius={0.015} />
      {[-0.4, 0.4].map((x) =>
        [-0.2, 0.2].map((z) => (
          <Block
            key={`${x}${z}`}
            size={[0.04, 0.4, 0.04]}
            position={[x, 0, z]}
            color={C.ink}
            radius={0.01}
          />
        )),
      )}
      <group position={[0.32, 0.44, -0.14]}>
        <Block size={[0.1, 0.02, 0.1]} color={C.ink} radius={0.01} />
        <Block size={[0.02, 0.22, 0.02]} position={[0, 0.02, 0]} color={C.ink} radius={0.005} />
        <mesh position={[-0.05, 0.25, 0.02]} rotation={[0, 0, 0.6]} castShadow>
          <coneGeometry args={[0.06, 0.08, 16, 1, true]} />
          <meshStandardMaterial color={C.steel} side={THREE.DoubleSide} />
        </mesh>
      </group>
      <group position={[0, 0.44, 0]}>{children}</group>
    </group>
  );
}

/** A seated person, simple and friendly: chair, body, head. Role shows by colour and label. */
export function Person({
  position = [0, 0, 0] as V3,
  rotation = 0,
  tone = C.steel,
  seated = true,
}: {
  position?: V3;
  rotation?: number;
  tone?: string;
  seated?: boolean;
}) {
  const y = seated ? 0.26 : 0.36;
  return (
    <group position={position} rotation={[0, rotation, 0]}>
      {seated && (
        <>
          <Block size={[0.26, 0.04, 0.26]} position={[0, 0.22, 0]} color={C.ink} radius={0.012} />
          <Block
            size={[0.26, 0.26, 0.04]}
            position={[0, 0.26, -0.13]}
            color={C.ink}
            radius={0.012}
          />
          <Block size={[0.03, 0.22, 0.03]} position={[0, 0, 0]} color={C.ink} radius={0.01} />
        </>
      )}
      <mesh position={[0, y + 0.16, 0]} castShadow>
        <capsuleGeometry args={[0.09, 0.16, 6, 16]} />
        <Mat color={tone} />
      </mesh>
      <mesh position={[0, y + 0.42, 0]} castShadow>
        <sphereGeometry args={[0.075, 20, 20]} />
        <Mat color={C.umber} />
      </mesh>
    </group>
  );
}

/** Still illustrations are rendered without tags (`/__scene/..?notags`): their numbers would be made up. */
const NO_TAGS =
  typeof window !== "undefined" && new URLSearchParams(window.location.search).has("notags");

/** A small floating pin with a text tag drawn on it (colour is never the only signal). */
export function Tag({
  position,
  text,
  dark = false,
  w = 0.62,
}: {
  position: V3;
  text: string;
  dark?: boolean;
  w?: number;
}) {
  if (NO_TAGS) return null;
  const map = labelTexture(text, {
    bg: dark ? C.ink : C.paper50,
    fg: dark ? C.paper50 : C.ink,
    w: Math.round(w * 400),
  });
  return (
    <group position={position}>
      <mesh position={[0, -0.12, 0]}>
        <cylinderGeometry args={[0.006, 0.006, 0.24, 6]} />
        <meshBasicMaterial color={C.ink} />
      </mesh>
      <sprite scale={[w, 0.17, 1]} position={[0, 0.02, 0]}>
        <spriteMaterial map={map} depthTest={false} />
      </sprite>
    </group>
  );
}
