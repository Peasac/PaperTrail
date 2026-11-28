/** Cytoscape view of the Exposure Graph. Lazy-loaded with its page. Owner: P2. */
import { useEffect, useMemo, useRef } from "react";
import CytoscapeComponent from "react-cytoscapejs";
import type { Core, ElementDefinition, StylesheetStyle } from "cytoscape";
import type { GraphOut } from "@/api/exposure";

const INK = "#290907";
const UMBER = "#57473A";
const MOSS = "#6E8658";
const STEEL = "#73A1B2";
const MIST = "#D0D5CE";
const PAPER = "#F7F4EF";

const STYLE: StylesheetStyle[] = [
  {
    selector: "node",
    style: { "font-family": "DM Sans Variable, sans-serif", "font-size": 9, color: INK },
  },
  {
    selector: 'node[type="person"]',
    style: {
      shape: "ellipse",
      width: 34,
      height: 34,
      "background-color": INK,
      label: "data(label)",
      color: PAPER,
      "text-valign": "center",
      "font-size": 9,
      "font-weight": 600,
    },
  },
  {
    selector: 'node[type="question"]',
    style: {
      shape: "rectangle",
      width: 9,
      height: 9,
      "background-color": MIST,
      "border-width": 1,
      "border-color": UMBER,
    },
  },
  {
    selector: 'node[type="question"][?decoy]',
    style: { shape: "diamond", width: 13, height: 13, "background-color": UMBER },
  },
  {
    selector: 'node[type="session"]',
    style: { shape: "ellipse", width: 7, height: 7, "background-color": STEEL },
  },
  {
    selector: 'node[type="device"]',
    style: {
      shape: "triangle",
      width: 16,
      height: 16,
      "background-color": UMBER,
      label: "data(label)",
      "font-size": 8,
      "text-valign": "bottom",
      "text-margin-y": 3,
    },
  },
  {
    selector: 'node[type="room"]',
    style: {
      shape: "round-rectangle",
      width: 44,
      height: 18,
      "background-color": MOSS,
      label: "data(label)",
      "font-size": 8,
      "text-valign": "center",
      "text-wrap": "ellipsis",
      "text-max-width": "70px",
    },
  },
  {
    selector: "edge",
    style: { width: 0.6, "line-color": UMBER, opacity: 0.18, "curve-style": "haystack" },
  },
  { selector: ".dim", style: { opacity: 0.08 } },
  { selector: "edge.hl", style: { opacity: 0.7, width: 1.1, "line-color": INK } },
  {
    selector: "node.hl[type='question']",
    style: {
      "background-color": PAPER,
      "border-color": INK,
      "border-width": 1.5,
      width: 12,
      height: 12,
    },
  },
  { selector: "node.onpaper", style: { "border-color": INK, "border-width": 2.5 } },
  { selector: "node.focus", style: { "border-width": 3, "border-color": STEEL } },
];

interface Props {
  data: GraphOut;
  selected: string | null;
  onSelect: (code: string | null) => void;
  onPaper: Set<string>;
  showSessions: boolean;
}

export default function Graph({ data, selected, onSelect, onPaper, showSessions }: Props) {
  const cy = useRef<Core | null>(null);
  const elements = useMemo<ElementDefinition[]>(() => {
    const keep = new Set(
      data.nodes
        .filter((n) => showSessions || n.type === "person" || n.type === "question")
        .map((n) => n.id),
    );
    // Preset layout: people on a ring; everything else sits at the centre of the
    // people it connects to, pushed outwards, so shared questions fall between people.
    const people = data.nodes.filter((n) => n.type === "person");
    const R = 260;
    const pos = new Map<string, { x: number; y: number }>();
    people.forEach((p, i) => {
      const a = (i / Math.max(people.length, 1)) * Math.PI * 2 - Math.PI / 2;
      pos.set(p.id, { x: Math.cos(a) * R, y: Math.sin(a) * R });
    });
    const links = new Map<string, string[]>();
    for (const e of data.edges) {
      for (const [a, b] of [
        [e.source, e.target],
        [e.target, e.source],
      ] as const) {
        if (!links.has(a)) links.set(a, []);
        links.get(a)!.push(b);
      }
    }
    const place = (id: string, k: number, out: number, spread: number) => {
      const owners = (links.get(id) ?? []).map((o) => pos.get(o)).filter(Boolean) as {
        x: number;
        y: number;
      }[];
      if (!owners.length) return;
      const cx = owners.reduce((a, o) => a + o.x, 0) / owners.length;
      const cy = owners.reduce((a, o) => a + o.y, 0) / owners.length;
      const len = Math.hypot(cx, cy) || 1;
      const shared = owners.length > 1;
      const f = shared ? 0.55 : out;
      const ang = k * 2.39996; // golden-angle spiral around the anchor
      const r = spread * Math.sqrt((k % 40) + 1);
      pos.set(id, {
        x: (cx / len) * len * f + Math.cos(ang) * r,
        y: (cy / len) * len * f + Math.sin(ang) * r,
      });
    };
    const order: Record<string, [number, number]> = {
      question: [1.55, 9],
      session: [2.1, 11],
      device: [2.5, 14],
      room: [0, 0],
    };
    const counters = new Map<string, number>();
    for (const t of ["question", "session", "device"] as const) {
      for (const n of data.nodes.filter((x) => x.type === t && keep.has(x.id))) {
        const anchor = (links.get(n.id) ?? [])[0] ?? "";
        const k = counters.get(anchor + t) ?? 0;
        counters.set(anchor + t, k + 1);
        place(n.id, k, order[t]![0], order[t]![1]);
      }
    }
    const rooms = data.nodes.filter((n) => n.type === "room" && keep.has(n.id));
    rooms.forEach((r, i) => pos.set(r.id, { x: (i - (rooms.length - 1) / 2) * 120, y: 0 }));
    return [
      ...data.nodes
        .filter((n) => keep.has(n.id))
        .map((n) => ({ data: { ...n }, position: pos.get(n.id) ?? { x: 0, y: 0 } })),
      ...data.edges
        .filter((e) => keep.has(e.source) && keep.has(e.target))
        .map((e) => ({
          data: { id: `${e.source}>${e.target}`, source: e.source, target: e.target, type: e.type },
        })),
    ];
  }, [data, showSessions]);

  useEffect(() => {
    const c = cy.current;
    if (!c) return;
    c.batch(() => {
      c.elements().removeClass("dim hl focus onpaper");
      c.nodes('[type="question"]').forEach((n) => {
        if (onPaper.has(String(n.id()).slice(2))) n.addClass("onpaper");
      });
      if (selected) {
        const p = c.getElementById(`p:${selected}`);
        if (p.nonempty()) {
          let hood = p.closedNeighborhood();
          if (showSessions) hood = hood.union(hood.nodes('[type="session"]').closedNeighborhood());
          c.elements().not(hood).addClass("dim");
          hood.addClass("hl");
          p.addClass("focus");
        }
      }
    });
  }, [selected, onPaper, elements, showSessions]);

  return (
    <CytoscapeComponent
      elements={elements}
      stylesheet={STYLE}
      layout={{ name: "preset", fit: true, padding: 40 }}
      cy={(c) => {
        if (cy.current === c) return;
        cy.current = c;
        c.on("tap", "node[type='person']", (e) => onSelect(String(e.target.data("label"))));
        c.on("tap", (e) => {
          if (e.target === c) onSelect(null);
        });
      }}
      style={{ position: "absolute", inset: 0 }}
      minZoom={0.3}
      maxZoom={3}
      wheelSensitivity={0.2}
    />
  );
}
