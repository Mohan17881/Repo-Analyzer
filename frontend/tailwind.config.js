/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        "neo-yellow": "#FFE600",
        "neo-pink": "#FF6B6B",
        "neo-purple": "#C7B9FF",
        "neo-gray": "#6B6B6B",
      },
      fontFamily: {
        mono: ["JetBrains Mono", "monospace"],
        grotesk: ["Space Grotesk", "sans-serif"],
      },
      borderWidth: {
        "3": "3px",
      }
    },
  },
  plugins: [],
}