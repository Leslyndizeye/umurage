import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./features/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#17191c",
        sand: "#F1EBDD",
        blue: "#246BFD",
        mist: "#f2f2f3",
        fog: "#fafafb",
        slate: "#777b86",
        peach: "#fbe1d1",
        sienna: "#5d2a1a",
        white: "#FFFFFF",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ["Playfair Display", "Georgia", "serif"],
      },
      borderRadius: { "4xl": "24px" },
    },
  },
  plugins: [],
};

export default config;
