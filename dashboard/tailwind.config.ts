import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // v4 编辑级 brutalist 调色(Saving Goal 灵感 + 1 个 coral 点睛色)
        ink:      "#0a0a0f",
        paper:    "#f4f1ea",
        coral:    "#E8765A",   // ⭐ 唯一点睛色(不是 teal)
        "coral-deep": "#C9523A",
        sage:     "#C8D4B8",
        olive:    "#9A9750",
        lavender: "#A6A2D8",
        bone:     "#EFE9DC",
        carbon:   "#1c1c22",
        // 旧的 bywood / flywheel 色板和 spin / gradient / float 动画随死组件一起删了 (D-234, 生成的 CSS 逐字不变)
      },
    },
  },
  plugins: [],
};

export default config;
