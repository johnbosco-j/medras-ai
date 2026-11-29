import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        ivory: "var(--bg-ivory)",
        linen: "var(--surface-linen)",
        ink: "var(--ink)",
        inkMuted: "var(--ink-muted)",
        surface: "var(--surface)",
        electric: "#0047DF",
        electricHover: "#0038B8",
        electricTint: "var(--electric-tint)",
        sunYellow: "#FFE46B",
        yellowTint: "var(--yellow-tint)",
        lilac: "#EADBF8",
        powderBlue: "#DCE6FF",
        mint: "#D4EDDF",
        peach: "#FBE3C5",
        teal: "var(--teal-accent)",
        darkCanvas: "#11161D",
      },
      borderRadius: {
        card: "22px",
        control: "14px",
      },
      boxShadow: {
        editorial:
          "0 1px 2px rgba(23, 25, 31, 0.04), 0 12px 32px -12px rgba(23, 25, 31, 0.10)",
        editorialLg:
          "0 2px 6px rgba(23, 25, 31, 0.05), 0 22px 48px -16px rgba(23, 25, 31, 0.14)",
        offset: "0 10px 28px -12px rgba(23, 25, 31, 0.12)",
        offsetSm: "0 4px 12px -4px rgba(23, 25, 31, 0.08)",
      },
      fontFamily: {
        sans: [
          "var(--font-sans)",
          "var(--font-tamil)",
          "'Avenir Next'",
          "system-ui",
          "sans-serif",
        ],
        serif: ["var(--font-serif)", "Georgia", "'Times New Roman'", "serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;
