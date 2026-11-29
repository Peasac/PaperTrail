/**
 * The custody world as an isometric diorama: the press, the warehouse and three exam
 * centres on one island, joined by roads. Fed by real packet data on the Command
 * Centre (vans for containers on the road, envelope stacks at centres, an ink roof
 * and tag on a centre with an urgent alert); without data it shows the demo story,
 * for the login page. Every count is also written next to the scene.
 */
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { C } from "./materials";
import type { SceneBaseProps } from "./registry";
import type { CustodyItem, CustodySite } from "./CustodyScene";
import { IsoStage } from "./iso/IsoStage";
import {
  BookletStack,
  Crate,
  Envelope,
  ExamCentre,
  Island,
  Lamp,
  PressHall,
  Road,
  Tag,
  Tree,
  Van,
  Warehouse,
} from "./iso/props";

interface Props extends SceneBaseProps {
  sites?: CustodySite[];
  items?: CustodyItem[];
  tags?: boolean;
}

type P2 = [number, number];
const PRESS: P2 = [-2.3, -1.25];
const WH: P2 = [-0.1, -0.15];
const CENTRES: P2[] = [
  [2.25, 1.2],
  [2.15, -1.45],
  [-1.85, 1.55],
];

function useLayout(sites: CustodySite[] | undefined) {
  return useMemo(() => {
    const pos: Record<string, P2> = {};
    const centres = (sites ?? []).filter((s) => s.kind === "centre");
    for (const s of sites ?? []) {
      if (s.kind === "press") pos[s.key] = PRESS;
      if (s.kind === "warehouse") pos[s.key] = WH;
    }
    centres.forEach((s, i) => (pos[s.key] = CENTRES[i % CENTRES.length]!));
    return { pos, centres };
  }, [sites]);
}

/** A van driving the warehouse-to-centre road; `progress` from the data, plus idle drift. */
function MovingVan({
  from,
  to,
  progress,
  still,
  alert,
}: {
  from: P2;
  to: P2;
  progress: number;
  still?: boolean;
  alert?: boolean;
}) {
  const ref = useRef<THREE.Group>(null);
  const angle = Math.atan2(to[0] - from[0], to[1] - from[1]);
  useFrame((s) => {
    if (!ref.current) return;
    const wobble = still ? 0 : Math.sin(s.clock.getElapsedTime() * 0.6) * 0.03;
    const p = Math.min(0.92, Math.max(0.08, progress + wobble));
    ref.current.position.set(
      from[0] + (to[0] - from[0]) * p,
      0.04,
      from[1] + (to[1] - from[1]) * p,
    );
    if (!still)
      ref.current.position.y = 0.04 + Math.abs(Math.sin(s.clock.getElapsedTime() * 8)) * 0.006;
  });
  return (
    <group ref={ref}>
      <Van rotation={angle} alert={alert} />
    </group>
  );
}

export default function WorldScene({ sites, items, still, lowDetail, tags = true }: Props) {
  const { pos, centres } = useLayout(sites);
  const demo = !sites?.length;
  const centreList: { key: string; label: string; at: P2 }[] = demo
    ? [
        { key: "a", label: "C212", at: CENTRES[0]! },
        { key: "b", label: "C214", at: CENTRES[1]! },
        { key: "c", label: "C219", at: CENTRES[2]! },
      ]
    : centres.map((s) => ({
        key: s.key,
        label: s.label.split(/[ ,·]/)[0] ?? s.label,
        at: pos[s.key]!,
      }));

  const byCentre = useMemo(() => {
    const out: Record<string, CustodyItem[]> = {};
    for (const it of items ?? []) {
      if (it.type !== "envelope" || !it.siteKey || it.status === "in_transit") continue;
      (out[it.siteKey] ??= []).push(it);
    }
    return out;
  }, [items]);
  const onRoad = (items ?? []).filter((it) => it.type === "container" && !it.siteKey && it.toKey);
  const atPress = (items ?? []).filter((it) => it.siteKey && pos[it.siteKey] === PRESS);

  return (
    <IsoStage size={[6.6, 4.6, 1.5]} centerY={0.2} shadow={!lowDetail}>
      <Island w={6.6} d={4.6} />
      <Road from={PRESS} to={WH} />
      {centreList.map((c) => (
        <Road key={c.key} from={WH} to={c.at} />
      ))}

      <PressHall position={[PRESS[0], 0, PRESS[1]]} />
      <BookletStack
        position={[PRESS[0] + 0.85, 0.02, PRESS[1] + 0.25]}
        count={demo ? 5 : Math.min(8, 2 + atPress.length)}
        seed={7}
      />
      <Warehouse position={[WH[0], 0, WH[1]]} />
      <Crate position={[WH[0] - 0.95, 0.02, WH[1] + 0.25]} code="C-05" />
      <Crate position={[WH[0] - 0.95, 0.26, WH[1] + 0.25]} code="C-06" tone={C.steel} />

      {centreList.map((c, i) => {
        const env = byCentre[c.key] ?? [];
        const red = env.filter((e) => e.status === "alert").length;
        const opened = env.filter((e) => e.status === "opened").length;
        const count = demo ? [4, 3, 3][i]! : env.length;
        return (
          <group key={c.key}>
            <ExamCentre position={[c.at[0], 0, c.at[1]]} label={c.label} alert={red > 0} />
            {Array.from({ length: Math.min(count, 6) }, (_, k) => (
              <Envelope
                key={k}
                position={[c.at[0] - 0.75, 0.02 + k * 0.055, c.at[1] + 0.32]}
                rotation={0.15 * Math.sin(k * 3)}
                code={`E-${4467 + i * 10 + k}`}
                state={k < red ? "alert" : k < red + opened ? "open" : "sealed"}
              />
            ))}
            {tags && (
              <Tag
                position={[c.at[0], 1.55, c.at[1]]}
                text={red ? `${c.label} · ${red} urgent` : `${c.label} · ${count} here`}
                dark={red > 0}
                w={red ? 0.95 : 0.85}
              />
            )}
          </group>
        );
      })}

      {demo ? (
        <>
          <MovingVan from={WH} to={CENTRES[1]!} progress={0.45} still={still} />
          <MovingVan from={WH} to={CENTRES[2]!} progress={0.6} still={still} />
        </>
      ) : (
        onRoad.map((it, i) => {
          const to = (it.toKey && pos[it.toKey]) || CENTRES[i % 3]!;
          return (
            <MovingVan
              key={it.id}
              from={WH}
              to={to}
              progress={it.progress ?? 0.5}
              still={still}
              alert={it.status === "alert"}
            />
          );
        })
      )}

      {tags && <Tag position={[PRESS[0], 1.7, PRESS[1]]} text="Press" w={0.5} />}
      {tags && <Tag position={[WH[0], 1.35, WH[1]]} text="Warehouse" w={0.75} />}

      {!lowDetail && (
        <>
          <Tree position={[-2.9, 0, 0.4]} />
          <Tree position={[-2.6, 0, 0.75]} scale={0.8} />
          <Tree position={[0.9, 0, 1.9]} />
          <Tree position={[1.2, 0, 1.75]} scale={0.7} />
          <Tree position={[2.9, 0, -0.3]} scale={0.9} />
          <Tree position={[-0.6, 0, -1.9]} scale={0.85} />
          <Tree position={[0.4, 0, -2.0]} scale={0.7} />
          <Lamp position={[-1.2, 0, -0.8]} />
          <Lamp position={[1.0, 0, 0.55]} />
          <Lamp position={[0.9, 0, -0.9]} />
        </>
      )}
    </IsoStage>
  );
}
