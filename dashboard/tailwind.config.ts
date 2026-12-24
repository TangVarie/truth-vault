import type { Config } from "tailwindcss";

/** 色值只有一份, 在 app/globals.css 的变量里 (芭梧线上设计 v7.0); 这里只起名字, 让 bg-field、text-t2 这样写得出来。 */
const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        field: "var(--field)", ink: "var(--ink)", tint: "var(--tint)",
        page: "var(--bg)", surface: "var(--surface)", fill: "var(--fill)",
        t1: "var(--t1)", t2: "var(--t2)", t3: "var(--t3)",
        primary: "var(--primary)", mark: "var(--accent-mark)", danger: "var(--danger)",
      },
      borderRadius: { control: "var(--radius-control)", container: "var(--radius-container)" },
      fontFamily: { sans: ["var(--f-sans)"], dsp: ["var(--f-dsp)"], num: ["var(--f-num)"] },
    },
  },
  plugins: [],
};

export default config;
