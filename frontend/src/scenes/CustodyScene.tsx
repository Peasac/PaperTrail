/**
 * Command Centre: the custody chain in 3D, driven by real packet data.
 * Press, warehouse and centres stand where they are on the map; containers on
 * the road move along their route (estimated between scans); envelopes stack at
 * their centre: plain = arrived, moss = opened, ink with a ring = open red alert.
 * Every number here is also written next to the scene.
 */
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { ContactShadows, Html } from "@react-three/drei";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import { useFitCamera } from "./fit";

export interface CustodySite {
  key: string;
  label: string;
  kind: "press" | "warehouse" | "centre";
  lat: number;
  lng: number;
}
export interface CustodyItem {
  id: string;
  type: "envelope" | "container";
  status: string;
  lat: number;
  lng: number;
  estimated: boolean;
  siteKey: string | null; // where it rests, null when on the road
  fromKey?: string;
  toKey?: string;
  progress?: number;
}
interface Props extends SceneBaseProps {
  sites?: CustodySite[];
  items?: CustodyItem[];
}

const SPAN = 7; // world units across the widest side

function useProjection(sites: CustodySite[]) {
  return useMemo(() => {
    const lats = sites.map((s) => s.lat);
    const lngs = sites.map((s) => s.lng);
    const midLat = (Math.min(...lats) + Math.max(...lats)) / 2;
    const midLng = (Math.min(...lngs) + Math.max(...lngs)) / 2;
    const k = Math.cos((midLat * Math.PI) / 180);
    const w = (Math.max(...lngs) - Math.min(...lngs)) * k || 1;
    const h = Math.max(...lats) - Math.min(...lats) || 1;
    const scale = SPAN / Math.max(w, h);
    return (lat: number, lng: number) =>
      new THREE.Vector3((lng - midLng) * k * scale, 0, -(lat - midLat) * scale);
  }, [sites]);
}

function arc(a: THREE.Vector3, b: THREE.Vector3) {
  const mid = a.clone().add(b).multiplyScalar(0.5);
  mid.y = 0.35 + a.distanceTo(b) * 0.18;
  return new THREE.QuadraticBezierCurve3(a.clone().setY(0.25), mid, b.clone().setY(0.25));
}

const SITE_SIZE: Record<CustodySite["kind"], [number, number, number]> = {
  press: [0.55, 0.9, 0.55],
  warehouse: [1.0, 0.42, 0.6],
  centre: [0.62, 0.55, 0.62],
};

function Pulse({ position }: { position: THREE.Vector3 }) {
  const ref = useRef<THREE.Mesh>(null);
  useFrame((s) => {
    if (!ref.current) return;
    const t = (s.clock.getElapsedTime() % 1.6) / 1.6;
    ref.current.scale.setScalar(0.6 + t * 1.4);
    (ref.current.material as THREE.MeshBasicMaterial).opacity = 0.6 * (1 - t);
  });
  return (
    <mesh ref={ref} position={position} rotation={[-Math.PI / 2, 0, 0]}>
      <ringGeometry args={[0.16, 0.2, 40]} />
      <meshBasicMaterial color={C.ink} transparent />
    </mesh>
  );
}

export default function CustodyScene({ still, lowDetail, sites = [], items = [] }: Props) {
  const project = useProjection(
    sites.length ? sites : [{ key: "x", label: "", kind: "centre", lat: 0, lng: 0 }],
  );
  const group = useRef<THREE.Group>(null);
  useFitCamera(SPAN + 3.4, 3.4, 4.6, 0.92);

  const pos = useMemo(
    () => Object.fromEntries(sites.map((s) => [s.key, project(s.lat, s.lng)])),
    [sites, project],
  );
  const routes = useMemo(() => {
    const press = sites.find((s) => s.kind === "press");
    const wh = sites.find((s) => s.kind === "warehouse");
    if (!press || !wh) return [];
    const list = [{ key: "press-warehouse", curve: arc(pos[press.key]!, pos[wh.key]!) }];
    for (const c of sites.filter((s) => s.kind === "centre")) {
      list.push({ key: `warehouse-${c.key}`, curve: arc(pos[wh.key]!, pos[c.key]!) });
    }
    return list;
  }, [sites, pos]);
  const curveFor = (from?: string, to?: string) =>
    routes.find((r) => r.key === `${from}-${to}`)?.curve ?? null;

  // envelopes resting at a centre: one pile per centre, ordered alert > opened > arrived
  const piles = useMemo(() => {
    const out: Record<string, CustodyItem[]> = {};
    for (const it of items) {
      if (it.type !== "envelope" || !it.siteKey || it.status === "in_transit") continue;
      (out[it.siteKey] ??= []).push(it);
    }
    const rank = (s: string) => (s === "alert" ? 0 : s === "opened" ? 1 : 2);
    for (const k of Object.keys(out)) out[k]!.sort((a, b) => rank(b.status) - rank(a.status));
    return out;
  }, [items]);
  const onRoad = items.filter(
    (it) => it.type === "container" && !it.siteKey && it.fromKey && it.toKey,
  );
  const parked = items.filter((it) => it.type === "container" && it.siteKey);

  useFrame((s) => {
    if (still || !group.current) return;
    group.current.rotation.y = Math.sin(s.clock.getElapsedTime() * 0.12) * 0.18;
  });

  return (
    <>
      <ambientLight intensity={0.85} />
      <hemisphereLight args={[C.paper, C.umber, 0.35]} />
      <directionalLight position={[4, 8, 5]} intensity={1.3} />
      <group ref={group}>
        {/* table */}
        <mesh position={[0, -0.06, 0]} receiveShadow>
          <boxGeometry args={[SPAN + 1.6, 0.08, SPAN * 0.78]} />
          <meshStandardMaterial color={C.paper50} roughness={1} />
        </mesh>
        {/* routes */}
        {routes.map((r) => (
          <mesh key={r.key}>
            <tubeGeometry args={[r.curve, lowDetail ? 24 : 64, 0.012, 6, false]} />
            <meshStandardMaterial color={C.umber} transparent opacity={0.55} />
          </mesh>
        ))}
        {/* sites */}
        {sites.map((s) => {
          const p = pos[s.key]!;
          const [w, h, d] = SITE_SIZE[s.kind];
          return (
            <group key={s.key} position={p}>
              <mesh position={[0, h / 2, 0]}>
                <boxGeometry args={[w, h, d]} />
                <meshStandardMaterial
                  color={s.kind === "centre" ? C.mist : C.umber}
                  roughness={0.9}
                />
              </mesh>
              <Html position={[0, h + 0.28, 0]} center distanceFactor={9} zIndexRange={[10, 0]}>
                <span className="whitespace-nowrap rounded bg-paper-50/90 px-1.5 py-px font-mono text-[11px] text-ink">
                  {s.label}
                </span>
              </Html>
            </group>
          );
        })}
        {/* envelope piles at centres */}
        {Object.entries(piles).map(([key, list]) => {
          const base = pos[key];
          if (!base) return null;
          return list.map((it, i) => {
            const y = 0.02 + i * 0.045;
            const color =
              it.status === "alert" ? C.ink : it.status === "opened" ? C.moss : C.paper50;
            const at = new THREE.Vector3(base.x + 0.62, y, base.z + 0.05);
            return (
              <group key={it.id}>
                <mesh position={at} rotation={[0, (i % 3) * 0.05 - 0.05, 0]}>
                  <boxGeometry args={[0.42, 0.035, 0.3]} />
                  <meshStandardMaterial color={color} roughness={0.85} />
                </mesh>
                {it.status === "alert" && (
                  <>
                    {!still && <Pulse position={new THREE.Vector3(at.x, 0.01, at.z)} />}
                    <Html
                      position={[at.x + 0.42, y + 0.08, at.z]}
                      center
                      distanceFactor={9}
                      zIndexRange={[20, 10]}
                    >
                      <span className="whitespace-nowrap rounded bg-ink px-1.5 py-px font-mono text-[11px] text-paper">
                        {it.id}
                      </span>
                    </Html>
                  </>
                )}
              </group>
            );
          });
        })}
        {/* containers parked at a site */}
        {parked.map((it, i) => {
          const base = pos[it.siteKey!];
          if (!base) return null;
          return (
            <mesh key={it.id} position={[base.x - 0.6, 0.12, base.z + (i % 2) * 0.3 - 0.15]}>
              <boxGeometry args={[0.3, 0.22, 0.24]} />
              <meshStandardMaterial color={C.steel} roughness={0.7} />
            </mesh>
          );
        })}
        {/* containers on the road (position estimated between scans) */}
        {onRoad.map((it) => {
          const curve = curveFor(it.fromKey, it.toKey);
          if (!curve) return null;
          const p = curve.getPointAt(it.progress ?? 0.5);
          return (
            <group key={it.id} position={p}>
              <mesh>
                <boxGeometry args={[0.3, 0.22, 0.24]} />
                <meshStandardMaterial color={C.steel} roughness={0.6} />
              </mesh>
              <Html position={[0, 0.3, 0]} center distanceFactor={9} zIndexRange={[15, 5]}>
                <span className="whitespace-nowrap rounded border border-ink/20 bg-paper-50/95 px-1.5 py-px font-mono text-[11px] text-ink">
                  {it.id} · est.
                </span>
              </Html>
            </group>
          );
        })}
      </group>
      <ContactShadows
        position={[0, -0.1, 0]}
        opacity={0.25}
        scale={14}
        blur={2.4}
        far={3}
        color={C.ink}
      />
    </>
  );
}
