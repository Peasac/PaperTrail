import type { Config } from "tailwindcss";

/**
 * PaperTrail theme. Source of truth: docs/DESIGN.md (sections 3 and 4).
 * No other hues: tints come from opacity (`ink/10`) or the paper tints below.
 */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#290907",
        umber: "#57473A",
        moss: "#6E8658",
        steel: "#73A1B2",
        mist: "#D0D5CE",
        paper: {
          DEFAULT: "#EFE9E1",
          50: "#F7F4EF", // raised tile surface (paper lightened)
          200: "#E6DED3", // pressed / hover surface (paper darkened)
        },
      },
      fontFamily: {
        // display: headings and big numbers (Instrument Serif); brand: the wordmark only
        display: ['"Instrument Serif"', "ui-serif", "Georgia", "serif"],
        brand: ['"Michroma"', "ui-sans-serif", "system-ui", "sans-serif"],
        sans: ['"DM Sans Variable"', '"Noto Sans Devanagari"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono Variable"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      fontSize: {
        // [phone, desktop] handled with responsive classes; values here are desktop
        // one role scale (Impeccable typeset): display roles in the serif, the rest in DM Sans
        "display-xl": ["clamp(2.75rem, 1.6rem + 3.6vw, 5rem)", { lineHeight: "0.98", letterSpacing: "-0.015em" }],
        "display-lg": ["clamp(2.25rem, 1.5rem + 2.2vw, 3.5rem)", { lineHeight: "1", letterSpacing: "-0.01em" }],
        "display-md": ["clamp(1.75rem, 1.35rem + 1vw, 2.25rem)", { lineHeight: "1.05", letterSpacing: "-0.005em" }],
        stat: ["clamp(2.25rem, 1.7rem + 1.6vw, 3.25rem)", { lineHeight: "1", letterSpacing: "-0.01em" }],
        micro: ["0.75rem", { lineHeight: "1.35", letterSpacing: "0.08em" }],
      },
      borderRadius: {
        tile: "20px",
      },
      boxShadow: {
        tile: "0 1px 0 rgba(41, 9, 7, 0.04), 0 8px 24px -16px rgba(41, 9, 7, 0.25)",
        lift: "0 2px 0 rgba(41, 9, 7, 0.04), 0 16px 32px -18px rgba(41, 9, 7, 0.35)",
      },
      ringColor: { DEFAULT: "#73A1B2" },
      // Emil Kowalski's curves: strong ease-out for UI, ease-in-out for on-screen movement
      transitionTimingFunction: {
        out: "cubic-bezier(0.23, 1, 0.32, 1)",
        "in-out": "cubic-bezier(0.77, 0, 0.175, 1)",
        drawer: "cubic-bezier(0.32, 0.72, 0, 1)",
      },
    },
  },
  plugins: [],
} satisfies Config;
