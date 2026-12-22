/**
 * 对外看板收尾按钮指到哪。
 * 联系方式填在环境变量 PUBLIC_CONTACT_URL (Vercel): 表单 / 企业微信链接 (https://…)、邮箱 (mailto:…) 或电话 (tel:…)。
 * 填了 → 显示「预约策略咨询」并指过去; 没填或填错 → 显示「返回首页」, 不放一个点了没用的咨询按钮。
 * 只认上面三种开头: 这个值会直接变成公开页上的链接。
 */
export function contactLink(raw: string | undefined = process.env.PUBLIC_CONTACT_URL): string | null {
  const s = raw?.trim();
  if (!s) return null;
  try {
    const u = new URL(s);
    if ((u.protocol === "https:" && !u.username && !u.password) || ((u.protocol === "mailto:" || u.protocol === "tel:") && u.pathname)) return u.href;
  } catch { /* 不是网址, 按没填算 */ }
  console.error("[dash] PUBLIC_CONTACT_URL 不是 https / mailto / tel 开头的链接, 收尾按钮先指回首页");
  return null;
}
