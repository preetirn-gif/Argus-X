/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        navy: {
          950: "#050914",
          900: "#081020",
          850: "#0b152a",
          800: "#0f1c36",
          700: "#162748",
        },
        electric: {
          500: "#2563eb",
          400: "#3b82f6",
        },
        cyanx: {
          500: "#06b6d4",
          400: "#22d3ee",
        },
      },
      boxShadow: {
        glow: "0 0 24px -6px rgba(34, 211, 238, 0.22)",
        card: "0 12px 32px -12px rgba(2, 6, 23, 0.75)",
      },
    },
  },
  plugins: [],
};
