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
