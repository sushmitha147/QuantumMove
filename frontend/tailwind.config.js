/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Space Grotesk"', '"Inter"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      colors: {
        obsidian: "#07080d",
        carbon: "#0d0f17",
        panel: "#121521",
        violetPulse: "#8b5cf6",
        electricBlue: "#38bdf8",
        mintAccent: "#a3e635",
      },
    },
  },
  plugins: [],
};
