import type { Metadata } from "next";
import { connection } from "next/server";
import Hill from "@/components/Hill";

/**
 * 404 页。样子照芭梧线上设计 (大号 404 + 回首页), 不用 Next 自带那版。下面两处是框架升级带来的变化, 这里改回 Next 14 时的样子(D-161)：
 * 1. 标签页标题：Next 16 + React 19 下，自带 404 页的 <title> 排到了根布局的站点标题后面，浏览器标签显示成站点标题。
 *    这里用 metadata 把标题定成 "404: This page could not be found."，和升级前一样；不另写 <title>。
 * 2. 不许缓存：Next 16 把 404 页构建成静态页，直接访问 /_not-found 或 /%62oard 这种编码过的地址时会带
 *    Cache-Control: s-maxage=31536000(前面要是有共享缓存，能存一年)。await connection() 让 404 页每次现做，
 *    回到和升级前一样的 private, no-store。
 * 页面上只有写死的字，不取数、不读 cookie。
 */
export const metadata: Metadata = { title: "404: This page could not be found." };

const css = `
.nf{position:relative;isolation:isolate;display:flex;flex-direction:column;align-items:flex-start;min-height:100svh;padding:12px clamp(20px,4.4vw,64px) 0;overflow:hidden;background:var(--surface);color:var(--t1)}
.nf>.logo{min-height:56px}
.nf h1{display:flex;flex-direction:column;margin:clamp(48px,11svh,140px) 0 32px}
.nf h1 .num{margin-left:-.04em;font-size:clamp(120px,26vw,360px);font-weight:800;font-stretch:112%;letter-spacing:-.05em;line-height:.86}
.nf h1 .dsp{margin-top:20px;font-size:clamp(28px,4vw,48px);line-height:1.3}
.nf>p{position:relative;z-index:1;margin-bottom:auto}
.nf .hill{position:absolute;inset-inline:0;bottom:min(0px,calc(100svh - 30.77vw - 560px));z-index:-1;width:100%;height:auto;color:var(--field)}
`;

export default async function NotFound() {
  await connection();
  return (
    <main className="nf">
      <style dangerouslySetInnerHTML={{ __html: css }} />
      <a href="/" aria-label="BYWOOD 芭梧,回公开首页" className="logo"><img src="/brand/bywood-horizontal-teal-on-light.svg" alt="" width={163} height={20} /></a>
      <h1><span className="num">404</span><span className="dsp">没有这一页</span></h1>
      <p><a href="/" className="btn">回首页</a></p>
      <Hill />
    </main>
  );
}
