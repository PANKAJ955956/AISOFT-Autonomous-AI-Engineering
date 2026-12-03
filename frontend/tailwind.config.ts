import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        surface: {
          950: "#090d16",
          900: "#0f1623",
          850: "#151f30",
          800: "#1c2940",
        },
      },
    },
  },
  plugins: [],
};

export default config;
