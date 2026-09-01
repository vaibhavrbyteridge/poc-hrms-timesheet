import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    // Override default screens to ensure proper responsive breakpoints
    // Single-column below 768px, multi-column at/above 768px (Req 17.6)
    screens: {
      sm: "480px",  // Small mobile adjustments
      md: "768px",  // Breakpoint: single → multi-column
      lg: "1024px", // Larger desktop
      xl: "1280px", // Wide desktop
      "2xl": "1536px", // Extra wide
    },
    extend: {
      colors: {
        // Design-token driven palette (ADP-inspired HRMS theme)
        ds: {
          navy900: "var(--navy-900)",
          navy800: "var(--navy-800)",
          navy700: "var(--navy-700)",
          accent: "var(--accent-500)",
          accent600: "var(--accent-600)",
          accent50: "var(--accent-50)",
          surface: "var(--surface)",
          page: "var(--page-bg)",
          border: "var(--border)",
          text: "var(--text-primary)",
          textmuted: "var(--text-secondary)",
          onnavy: "var(--text-on-navy)",
          onnavymuted: "var(--text-on-navy-muted)",
          success: "var(--success)",
          warning: "var(--warning)",
          danger: "var(--danger)",
          info: "var(--info)",
        },
        primary: {
          50: "#eff6ff",
          100: "#dbeafe",
          200: "#bfdbfe",
          300: "#93c5fd",
          400: "#60a5fa",
          500: "#3b82f6",
          600: "#2563eb",
          700: "#1d4ed8",   // 4.96:1 on white - WCAG AA compliant for normal text
          800: "#1e40af",
          900: "#1e3a8a",
        },
        // Dark navy theme colors matching the ADP-style design
        navy: {
          50: "#f0f4f8",
          100: "#d9e2ec",
          200: "#bcccdc",
          300: "#9fb3c8",
          400: "#829ab1",
          500: "#627d98",
          600: "#486581",
          700: "#334e68",
          800: "#243b53",
          900: "#102a43",
          950: "#0a1929",
        },
        // Accent colors for badges and highlights
        accent: {
          blue: "#2563eb",
          green: "#22c55e",
          yellow: "#f59e0b",
          orange: "#f97316",
          red: "#ef4444",
          purple: "#8b5cf6",
        },
      },
      // Ensure max-width supports up to 2560px viewport
      maxWidth: {
        "screen-2560": "2560px",
      },
      // Minimum width supports 320px viewport
      minWidth: {
        "320": "320px",
      },
    },
  },
  plugins: [],
};

export default config;
