/** Static stand-ins for the 3D scenes: shown while loading, without WebGL, or on errors. */
const INK = "#290907";
const UMBER = "#57473A";
const MOSS = "#6E8658";
const MIST = "#D0D5CE";
const PAPER50 = "#F7F4EF";

export function PaperStackFallback() {
  return (
    <svg viewBox="0 0 400 300" className="size-full" preserveAspectRatio="xMidYMid meet">
      {[0, 1, 2, 3, 4].map((i) => (
        <rect
          key={i}
          x={110 - i * 3}
          y={90 - i * 8}
          width="180"
          height="130"
          rx="4"
          fill={i % 2 ? MIST : PAPER50}
          stroke={UMBER}
          strokeOpacity=".25"
          transform={`rotate(${i - 2} 200 150)`}
        />
      ))}
      <path d="M60 230 C 140 260, 260 40, 350 70" stroke={INK} strokeWidth="2" fill="none" />
      <circle cx="270" cy="185" r="14" fill={MOSS} />
    </svg>
  );
}

export function EnvelopeFallback({ alert }: { alert?: boolean }) {
  return (
    <svg viewBox="0 0 400 300" className="size-full" preserveAspectRatio="xMidYMid meet">
      <rect
        x="80"
        y="70"
        width="240"
        height="160"
        rx="6"
        fill={PAPER50}
        stroke={UMBER}
        strokeOpacity=".3"
      />
      <path d="M80 70 L200 160 L320 70" fill={MIST} stroke={UMBER} strokeOpacity=".3" />
      <circle cx="200" cy="155" r="30" fill={PAPER50} stroke={alert ? INK : MOSS} strokeWidth="6" />
      <rect x="186" y="141" width="28" height="28" fill={INK} opacity=".8" />
    </svg>
  );
}

export function ChainFallback({
  count = 7,
  badIndex = null,
}: {
  count?: number;
  badIndex?: number | null;
}) {
  const n = Math.min(count, 7);
  const w = 400 / n;
  return (
    <svg viewBox="0 0 400 300" className="size-full" preserveAspectRatio="xMidYMid meet">
      {Array.from({ length: n }, (_, i) => {
        const bad = badIndex !== null && i === badIndex;
        const after = badIndex !== null && i > badIndex;
        return (
          <g key={i} opacity={after ? 0.4 : 1}>
            <rect
              x={i * w + w * 0.18}
              y="120"
              width={w * 0.64}
              height={w * 0.64}
              rx="6"
              fill={bad ? INK : after ? MIST : PAPER50}
              stroke={UMBER}
              strokeOpacity=".4"
            />
            {i < n - 1 && (
              <line
                x1={i * w + w * 0.82}
                y1={120 + w * 0.32}
                x2={(i + 1) * w + w * 0.18}
                y2={120 + w * 0.32}
                stroke={UMBER}
                strokeWidth="3"
              />
            )}
          </g>
        );
      })}
    </svg>
  );
}

export function CustodyFallback() {
  return (
    <svg viewBox="0 0 400 300" className="size-full" preserveAspectRatio="xMidYMid meet">
      <rect x="40" y="70" width="34" height="56" fill={UMBER} />
      <rect x="160" y="150" width="70" height="30" fill={UMBER} />
      {[
        [300, 70],
        [320, 200],
        [100, 230],
      ].map(([x, y]) => (
        <rect
          key={`${x}`}
          x={x}
          y={y}
          width="40"
          height="34"
          fill={MIST}
          stroke={UMBER}
          strokeOpacity=".4"
        />
      ))}
      <path
        d="M74 100 Q 120 90 160 160 M230 160 Q 270 90 300 90 M230 170 Q 280 190 320 215 M160 170 Q 130 220 140 240"
        stroke={UMBER}
        strokeOpacity=".6"
        fill="none"
        strokeDasharray="4 4"
      />
    </svg>
  );
}

export function TowersFallback({ heights = [9, 9, 7, 7, 2, 2, 0, 0] }: { heights?: number[] }) {
  const cap = 20;
  const n = heights.length;
  const w = 320 / Math.max(n, 1);
  return (
    <svg viewBox="0 0 400 300" className="size-full" preserveAspectRatio="xMidYMid meet">
      <line
        x1="30"
        x2="370"
        y1={250 - cap * 8}
        y2={250 - cap * 8}
        stroke="#73A1B2"
        strokeWidth="3"
        strokeDasharray="6 5"
      />
      {heights.map((h, i) => (
        <rect
          key={i}
          x={40 + i * w}
          y={250 - Math.max(2, h * 8)}
          width={w * 0.6}
          height={Math.max(2, h * 8)}
          fill={h > cap ? INK : h === 0 ? MIST : MOSS}
        />
      ))}
      <rect
        x="30"
        y="250"
        width="340"
        height="6"
        fill={PAPER50}
        stroke={UMBER}
        strokeOpacity=".3"
      />
    </svg>
  );
}

export function RebuildFallback({ removed = [] as number[] }: { removed?: number[] }) {
  const gone = new Set(removed);
  return (
    <svg viewBox="0 0 400 300" className="size-full" preserveAspectRatio="xMidYMid meet">
      <rect
        x="40"
        y="50"
        width="320"
        height="200"
        rx="6"
        fill={PAPER50}
        stroke={UMBER}
        strokeOpacity=".3"
      />
      {Array.from({ length: 45 }, (_, i) => (
        <rect
          key={i}
          x={56 + (i % 9) * 33}
          y={66 + Math.floor(i / 9) * 36}
          width="26"
          height="22"
          rx="2"
          fill={gone.has(i) ? INK : MIST}
          opacity={gone.has(i) ? 0.85 : 1}
        />
      ))}
    </svg>
  );
}

export function HelixFallback({ lit = 0 }: { lit?: number }) {
  return (
    <svg viewBox="0 0 400 300" className="size-full" preserveAspectRatio="xMidYMid meet">
      <rect
        x="130"
        y="30"
        width="140"
        height="240"
        rx="6"
        fill={PAPER50}
        stroke={UMBER}
        strokeOpacity=".3"
      />
      {Array.from({ length: 16 }, (_, i) => {
        const y = 40 + i * 14;
        const x = 200 + Math.sin(i * 0.8) * 50 * (i % 2 ? 1 : -1);
        return <circle key={i} cx={x} cy={y} r="6" fill={i < lit ? MOSS : MIST} />;
      })}
    </svg>
  );
}

export function AttackFallback() {
  return (
    <svg viewBox="0 0 400 300" className="size-full" preserveAspectRatio="xMidYMid meet">
      <path
        d="M130 40 L280 30 L290 260 L120 270 Z"
        fill={PAPER50}
        stroke={UMBER}
        strokeOpacity=".35"
      />
      {Array.from({ length: 9 }, (_, i) => (
        <line
          key={i}
          x1="145"
          x2={255 - (i % 3) * 20}
          y1={70 + i * 20}
          y2={66 + i * 20}
          stroke={UMBER}
          strokeOpacity=".5"
          strokeWidth="4"
        />
      ))}
      <rect x="245" y="40" width="28" height="28" fill={INK} />
    </svg>
  );
}
