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
        display: ['"Michroma"', "ui-sans-serif", "system-ui", "sans-serif"],
        sans: ['"DM Sans Variable"', '"Noto Sans Devanagari"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono Variable"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      fontSize: {
        // [phone, desktop] handled with responsive classes; values here are desktop
        "display-xl": ["3.5rem", { lineHeight: "1.1", letterSpacing: "0.04em" }],
        "display-lg": ["2.5rem", { lineHeight: "1.1", letterSpacing: "0.04em" }],
        "display-md": ["1.75rem", { lineHeight: "1.15", letterSpacing: "0.04em" }],
        micro: ["0.75rem", { lineHeight: "1.4" }],
      },
      borderRadius: {
        tile: "20px",
      },
      boxShadow: {
        tile: "0 1px 0 rgba(41, 9, 7, 0.04), 0 8px 24px -16px rgba(41, 9, 7, 0.25)",
        lift: "0 2px 0 rgba(41, 9, 7, 0.04), 0 16px 32px -18px rgba(41, 9, 7, 0.35)",
      },
      ringColor: { DEFAULT: "#73A1B2" },
      transitionTimingFunction: { out: "cubic-bezier(0.22, 1, 0.36, 1)" },
    },
  },
  plugins: [],
} satisfies Config;
