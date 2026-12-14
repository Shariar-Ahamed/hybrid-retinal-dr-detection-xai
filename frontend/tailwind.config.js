/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        clinical: {
          bg: "#141517",
          panel: "#181a1e",
          card: "#1c1e22",
          border: "#23262d",
          accent: "#4f75ff",
          sky: "#38bdf8",
        },
      },
    },
  },
  plugins: [],
};
