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
        ink: "#1E2428",
        sand: "#F1EBDD",
        blue: "#246BFD",
        green: "#287A58",
        white: "#FFFFFF",
      },
    },
  },
  plugins: [],
};

export default config;
