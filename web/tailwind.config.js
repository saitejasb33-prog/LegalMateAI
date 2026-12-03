/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#070B18",
          900: "#090D1B",
          800: "#0F162B",
          700: "#17203D",
        },
        electric: {
          500: "#246BFD",
          600: "#1D56DB",
        },
        cyber: {
          cyan: "#00F0FF",
        },
        violet: {
          500: "#8157FF",
          400: "#9B7BFF",
        },
        lavender: {
          50: "#F4F7FF",
          100: "#EEF3FF",
          200: "#DCE6FF",
          muted: "#94A8C7",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        display: ["Plus Jakarta Sans", "Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      boxShadow: {
        glow: "0 0 36px rgba(36, 107, 253, 0.30)",
        "glow-cyan": "0 0 28px rgba(0, 240, 255, 0.35)",
        "glow-violet": "0 0 42px rgba(129, 87, 255, 0.32)",
        card: "0 14px 38px -12px rgba(7, 11, 24, 0.16)",
      },
    },
  },
  plugins: [],
};
