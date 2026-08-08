import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: "#0b0f17",
        panel: "#131a26",
        panel2: "#0f1521",
        border: "#223049",
        muted: "#8ba0bd",
        accent: "#4f8cff",
        status: {
          idle: "#4b5563",
          running: "#3b82f6",
          success: "#22c55e",
          failed: "#ef4444",
          review: "#eab308",
        },
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
