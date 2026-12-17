// 登录后跳回哪一页 (next 参数): 登录页 (app/login/page.tsx) 和登录接口 (app/api/auth/login/route.ts) 共用这一份。
// 只认站内路径: 字符串、以单个 "/" 开头、不以 "//" 开头、不含 "\\"、不含控制字符, 任一不满足就回 /console。
// 控制字符那条: WHATWG URL 解析会先删掉制表符和换行, new URL("/\t/evil.example", base) 得到 https://evil.example/,
// 只看 "//" 拦不住 (链接里写 %09 / %0A / %0D, searchParams 解出来就是这几个字)。
// 链接里同名参数写了两次 (?next=a&next=b) 时 Next 给的是数组; 只认单个字符串。
const FALLBACK = "/console";
const CONTROL_CHARS = /[\u0000-\u001F\u007F]/;

export function sanitizeNext(n: unknown): string {
  if (typeof n !== "string" || !n.startsWith("/") || n.startsWith("//") || n.includes("\\") || CONTROL_CHARS.test(n)) {
    return FALLBACK;
  }
  return n;
}

// 接口那头再兜一层: 按请求地址解析, 换了 origin 就回 /console; 跳转用核过的这个 URL 本身, 只去掉 hash。
// 不能再拿 pathname 重新解析一遍: "/foo/..//evil.example" 规范化后 pathname 是 "//evil.example",
// 再 new URL 就成了协议相对地址 https://evil.example/ (codex review on truth-vault#435)。
export function sameOriginNext(n: unknown, base: string): URL {
  const b = new URL(base);
  const u = new URL(sanitizeNext(n), b);
  if (u.origin !== b.origin) return new URL(FALLBACK, b);
  u.hash = "";
  return u;
}
