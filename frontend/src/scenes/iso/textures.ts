/**
 * Canvas textures for the isometric props: printed paper, QR-like seal codes, labels,
 * engraved hashes. Drawn at runtime from our own data, so scenes never fetch assets.
 */
import * as THREE from "three";
import { C } from "../materials";

const cache = new Map<string, THREE.CanvasTexture>();

function make(key: string, w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) {
  const hit = cache.get(key);
  if (hit) return hit;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const g = canvas.getContext("2d");
  if (g) draw(g);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  cache.set(key, tex);
  return tex;
}

/** Small deterministic generator, so a seed always draws the same page. */
export function rng(seed: number) {
  let s = seed >>> 0 || 1;
  return () => {
    s ^= s << 13;
    s ^= s >>> 17;
    s ^= s << 5;
    return ((s >>> 0) % 10000) / 10000;
  };
}

/** A question paper page: header rule, numbered questions, option lines. */
export function pageTexture(seed = 1, tint: string = C.paper50) {
  return make(`page:${seed}:${tint}`, 256, 340, (g) => {
    const r = rng(seed);
    g.fillStyle = tint;
    g.fillRect(0, 0, 256, 340);
    g.fillStyle = C.ink;
    g.fillRect(20, 20, 120, 10);
    g.fillStyle = C.umber;
    g.fillRect(20, 36, 70, 5);
    g.fillRect(196, 18, 40, 40);
    g.fillStyle = tint;
    for (let i = 0; i < 5; i++)
      for (let j = 0; j < 5; j++) if (r() > 0.5) g.fillRect(200 + i * 7, 22 + j * 7, 6, 6);
    g.fillStyle = C.ink;
    g.fillRect(20, 62, 216, 2);
    let y = 82;
    for (let q = 0; q < 6 && y < 320; q++) {
      g.fillStyle = C.ink;
      g.fillRect(20, y, 10, 7);
      g.fillStyle = C.umber;
      const w = 120 + r() * 90;
      g.fillRect(38, y, w, 6);
      g.fillRect(38, y + 11, w * (0.4 + r() * 0.5), 6);
      y += 26;
      for (let o = 0; o < 2; o++) {
        g.fillStyle = "rgba(87,71,58,0.55)";
        g.fillRect(46, y, 60 + r() * 30, 5);
        g.fillRect(140, y, 50 + r() * 30, 5);
        y += 11;
      }
      y += 10;
    }
  });
}

/** A seal label with a QR-like code and a human code underneath. */
export function sealTexture(code: string, dark = false) {
  return make(`seal:${code}:${dark}`, 256, 160, (g) => {
    const bg = dark ? C.ink : C.paper50;
    const fg = dark ? C.paper50 : C.ink;
    g.fillStyle = bg;
    g.fillRect(0, 0, 256, 160);
    let h = 0;
    for (const ch of code) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    const r = rng(h);
    const cell = 10;
    const ox = 16;
    const oy = 16;
    g.fillStyle = fg;
    for (let i = 0; i < 12; i++)
      for (let j = 0; j < 12; j++) {
        const finder = (i < 3 && j < 3) || (i > 8 && j < 3) || (i < 3 && j > 8);
        if (finder || r() > 0.55) g.fillRect(ox + i * cell, oy + j * cell, cell - 1, cell - 1);
      }
    g.font = "600 30px 'JetBrains Mono Variable', ui-monospace, monospace";
    g.fillText(code, 150, 70);
    g.font = "500 16px 'DM Sans Variable', ui-sans-serif, sans-serif";
    g.fillStyle = dark ? C.mist : C.umber;
    g.fillText("signed seal", 150, 100);
  });
}

/** A plain text label (codes on crates, booths, blocks). */
export function labelTexture(text: string, opts: { bg?: string; fg?: string; w?: number } = {}) {
  const { bg = C.paper50, fg = C.ink, w = 256 } = opts;
  return make(`label:${text}:${bg}:${fg}:${w}`, w, 96, (g) => {
    g.fillStyle = bg;
    g.fillRect(0, 0, w, 96);
    g.fillStyle = fg;
    g.font = "600 46px 'DM Sans Variable', ui-sans-serif, sans-serif";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText(text, w / 2, 50);
  });
}

/** An engraved hash face for a ledger block. */
export function hashTexture(seq: number, broken = false) {
  return make(`hash:${seq}:${broken}`, 256, 256, (g) => {
    g.fillStyle = broken ? C.ink : C.paper50;
    g.fillRect(0, 0, 256, 256);
    const r = rng(seq * 7919 + 13);
    g.fillStyle = broken ? C.paper50 : C.ink;
    g.font = "700 54px 'JetBrains Mono Variable', ui-monospace, monospace";
    g.fillText(`#${seq}`, 22, 70);
    g.font = "500 22px 'JetBrains Mono Variable', ui-monospace, monospace";
    g.fillStyle = broken ? C.mist : C.umber;
    const hex = "0123456789abcdef";
    for (let line = 0; line < 4; line++) {
      let s = "";
      for (let k = 0; k < 14; k++) s += hex[Math.floor(r() * 16)];
      g.fillText(s, 22, 120 + line * 30);
    }
    if (broken) {
      g.strokeStyle = C.paper50;
      g.lineWidth = 6;
      g.beginPath();
      g.moveTo(150, 0);
      g.lineTo(120, 90);
      g.lineTo(170, 150);
      g.lineTo(130, 256);
      g.stroke();
    }
  });
}

/** Window grid for buildings: lit and unlit panes. */
export function windowsTexture(cols: number, rows: number, seed = 3) {
  return make(`win:${cols}:${rows}:${seed}`, 256, 256, (g) => {
    const r = rng(seed);
    g.fillStyle = C.paper;
    g.fillRect(0, 0, 256, 256);
    const cw = 256 / cols;
    const rh = 256 / rows;
    for (let i = 0; i < cols; i++)
      for (let j = 0; j < rows; j++) {
        g.fillStyle = r() > 0.35 ? C.steel : C.umber;
        g.fillRect(i * cw + cw * 0.2, j * rh + rh * 0.22, cw * 0.6, rh * 0.56);
        g.fillStyle = "rgba(247,244,239,0.5)";
        g.fillRect(i * cw + cw * 0.2, j * rh + rh * 0.22, cw * 0.6, rh * 0.12);
      }
  });
}
