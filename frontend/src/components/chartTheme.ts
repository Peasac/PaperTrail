/**
 * Recharts styling (DESIGN.md section 3). Series order: steel, moss, umber, ink, mist.
 * "Ours vs baseline": ours = moss, baselines = umber and mist.
 * Simulation charts carry the caption "From our synthetic Red Team runs".
 */
export const SERIES = ["#73A1B2", "#6E8658", "#57473A", "#290907", "#D0D5CE"] as const;

export const OURS = "#6E8658";
export const BASELINES = ["#57473A", "#D0D5CE"] as const;

export const chartTheme = {
  grid: { stroke: "rgba(41,9,7,0.08)", strokeDasharray: "3 3" },
  axis: {
    tick: { fill: "#57473A", fontSize: 12, fontFamily: '"DM Sans Variable", sans-serif' },
    axisLine: { stroke: "rgba(41,9,7,0.2)" },
    tickLine: false as const,
  },
  tooltip: {
    contentStyle: {
      background: "#F7F4EF",
      border: "1px solid rgba(41,9,7,0.15)",
      borderRadius: 12,
      fontSize: 13,
      color: "#290907",
    },
  },
  simulationCaption: "From our synthetic Red Team runs",
};
