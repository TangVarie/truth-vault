# 飞轮总看板 · Flywheel Dashboard

帆谷飞轮生态(**Truth Vault / autowriter / sanshengliubu** + 未来去中心化)的在线状态看板。
两个用途:**对外展示**(让人一眼看到飞轮活着、在转、有护城河)+ **对内自监测**(哪条管道卡了/红了)。

> 早期的设计与分阶段计划见 **[`../docs/24-dashboard-plan.md`](../docs/24-dashboard-plan.md)**(组件和页面设计已被 D-226~228 取代,现役路由和组件以本文件为准)。

## 路由
- `/` — **公开首页**:一句主张、四个战绩数、一张「心智 → 决策 → 复利」绕回来的图(每一步点开看怎么做)、一个看板入口和一个团队登录。
  `/` 和 `/board` 的数同一层(真实底座 + 合成展示战线,`lib/public-board-adjustments.ts`),各在大数上面写一次「公开展示口径」,不能删。
- `/board` — **对外数据看板**(免登录):公开展示口径的聚合数。同一个数只出现一次,标在它自己的图上;战线那张图面积 = 曝光,点一块,大数、爆款榜、命中方块一起换。命中方块:大方块 = 内容资产,左下角的小方块 = 展示爆款,面积按真实比例画。
  收尾按钮看环境变量 `PUBLIC_CONTACT_URL`(`lib/contact.ts`):填了联系方式就写「预约策略咨询」并指过去,没填就写「返回首页」。
- `/console` — **内部座舱**(要登录):真实口径 + 策略机理。最大的是「策略 × 受众」那张图(`components/ConsoleMatrix.tsx`,圆面积 = 篇数,空圈 = 没写过),点一格或用方向键走,旁边青底那块换成那一格的篇数和两边各自的命中率。登录闸有两道:`proxy.ts`(Next 16 之前叫 `middleware.ts`,2026-11-17 改名,逻辑没动)拦一次,`app/console/page.tsx` 在页面自己的服务端代码里再验一次会话(2026-11-15 加,不再只靠这一层)。
- `/login`、`/api/auth/*` — 团队口令登录 / 退出。
- `/console/workbench` — **工作台**(owner 另有口令,docs/35)。最上面一条按项目切开,宽窄 = 今天有几件事,点了跳到那一段;只有一个项目有事时不画。
- `/robots.txt` — 全站 Disallow(见下「对外页面的规矩」)。

## 界面的规矩(TV D-277)
不必要的小标签和说明字不写,让排版自己说话:没有眉题、没有标题下的解释句;有事的大、没事的安静;没取到写「—」不写 0;真口径每页只有一个「口径」入口;内部页打印时页眉印「内部,勿外发」。加东西之前先想能不能用位置、大小、图形说。

对外两页的总量要先读到各条战线才算得出来。战线(`v_dash_projects`)或分档(`v_dash_project_tier`)那份单独没读到(或者读到是空的)时,`/` 和 `/board` 都照整页没读到处理:写「—」和「同步中」,不拿只剩真实那部分的数顶上。`/console` 不经过这一层,照旧出数。

### 样子(2026-12-24 起用 BYWOOD 线上设计 v7.0)
颜色、字体、动效的取值只写在 `app/globals.css` 的变量里,`tailwind.config.ts` 从变量取;组件里不再自己写一套颜色。
- **颜色**:标志青 `--field`、墨 `--ink`、白和浅灰底。选中 = 青底墨字;要按的 = 墨底白字(深底上是青底墨字)。亮橘只表示「要去处理」(停了的端口、置顶掉了、快照不是今天的),别拿它当装饰。没有阴影、渐变、发光和循环播放的动画。
- **深浅**:公开页和登录页是浅色;`/console` 固定深色(`data-theme="dark"`);工作台跟系统走(`data-theme="auto"`)。
- **每页只有一个最大的东西**:首页是那句主张,`/board` 是累计内容曝光,`/login` 是口令框,`/console` 是策略 × 受众那张图,工作台是今天要看的那几篇现在的评论数。往页面上加东西时别盖过它。
- **字体**全在 `app/fonts/`,不取外网字体(`geist` 依赖删了)。正文用系统字体;数字和英文用 Archivo;大标题用 BW Display,只切了页面上写死的那些字(61KB)。标题要换字,先把新字加进 `app/fonts/display-chars.txt`,再重切一次,不然新字会掉回系统字体。源文件在 bywood-online 技能包的 `assets/kit/fonts/bw-display.woff2`(1.4MB,不进仓):
  ```bash
  pip install fonttools brotli
  pyftsubset <技能包>/assets/kit/fonts/bw-display.woff2 --text-file=app/fonts/display-chars.txt --flavor=woff2 --layout-features='*' --output-file=app/fonts/bw-display.woff2
  ```
- **标志**在 `public/brand/`(墨、白、浅底青三版),`components/Hill.tsx` 是标志里那座山的四条弧带,登录页和 404 用。工作台目录不许引 `@/components`(`scripts/check_workbench.py` 守着),所以没用它。
- 能点的都至少 44 高、键盘走得到、焦点看得见;系统开了「减少动态效果」就不动。

### 座舱口径(`/console` 页尾「口径」那张抽屉写的就是这些)
- **爆**:最终评论过线,含我方铺评。命中率高只说明更容易过评论线(W-64)。
- **人工确认(验证级爆款)**:运营在飞书人工标「爆贴/大爆」(状态字段,已剔伪爆贴)。
- **数值推断**:运营没标状态、评论数到 50 条推出来的爆(D-062),没经人工确认,不进飞轮、不对外。
- **命中率**:最上面那个只算人工确认的;各榜和战线表把数值推断也算进去。都是跨项目合计,没分稿件角色(W-64)。
- **四个榜列谁**:情绪杠杆、人性原型满 5 篇才列,受众、内容形态满 10 篇才列,各列前 7。最上面那句比的是用得最多的和满 20 篇里命中率最高的。
- **端口在线**:只判写作台、飞书投放表、指标快照三个每晚都写的:36 小时内在线,36–72 小时陈旧,更久掉线。essence 解析、ssll 资产库有新帖才动,不判。

## 技术栈
Next.js 16(App Router,构建默认 Turbopack)· React 19 · TypeScript · Tailwind 3 · `@supabase/supabase-js`(**服务端**查库)· 部署 Vercel。

- Node 至少 20.9(Next 16 的要求)。`package.json` 没写 `engines`,用的是 Vercel 项目设置里的 Node 版本;本机核过的是 Node 22。
- 没有 lint:Next 16 去掉了 `next lint`,看板之前也从没配过 ESLint(那条命令只会弹出配置问答),所以 `lint` 脚本删了。类型检查用 `npm run typecheck`。

## 本地跑
```bash
cd dashboard
npm install
cp .env.example .env.local   # 填 SUPABASE_URL + SUPABASE_ANON_KEY(看板只读聚合视图, 用 anon 够了; 见下「安全」)
npm run dev                  # http://localhost:3000
```

## 数据来源
三系统**共用一个 Supabase**(`kduysqedrclrfevrxiie`),不同 schema:`truth_vault` / `autowriter` / `public`。
看板服务端用 `lib/supabase.ts` 连库,用 `.schema("...")` 切换。Phase 2 起在 `truth-vault/schemas/dashboard_views_*.sql`
建只读聚合视图,前端只 `select` 干净视图。

## 部署到 Vercel(Phase 1)
1. Vercel → **New Project** → 连 GitHub repo `TangVarie/truth-vault`。
2. **Root Directory** 设为 `dashboard`(关键:从子目录部署)。
3. **Environment Variables** 配 `SUPABASE_URL` + `SUPABASE_ANON_KEY`(`/` 和 `/board` 只认 anon,没配就显示「同步中」;`/console` 在没配 anon 时还会用历史上配过的 `SUPABASE_SERVICE_ROLE_KEY`,但看板不需要它——2026-10-08 审计 B-12:Vercel 上若还挂着 service_role,换成 anon 后把 service_role 从 Vercel 删掉,少一个轮换点)。
4. Deploy → 得到 `*.vercel.app` 网址。现在线上的是 `https://truth-vault-ten.vercel.app`(12-22 核过);不带 `-ten` 的那个是别人的网站,别抄错。

## 自定义域名(Phase 4)
Vercel 项目 → **Settings → Domains** → 加域名 → 按提示配一条 DNS(CNAME)。后期随时换/加。

## 安全
- key(anon 或兼容的 service_role)**只在服务端**(Server Components)使用,**绝不进浏览器、绝不提交进 git**。公开页只 `select` GRANT 给 anon 的 7 个 `public.v_dash_*` 聚合视图,**anon key 就够**;service_role 能读写三个 schema 的一切,放在看板上是多余的爆炸半径。谁持有哪把 key 见 `RISKS.md` R-032 矩阵。
- `/console` 用自己的只读身份(L-21,**生产 2026-12-25 换好、权限也收了,D-293**):配了 `CONSOLE_DATABASE_URL` 就走只读角色 `tv_console_ro`(`lib/console-db.ts`),没配就用 anon(生产收权之后,用 anon 大部分块会空);页面最底下写着「读库身份 · 只读角色 / 公开钥匙」。
  换过去之后才能收回 anon 对内部视图的读权限。两份 SQL 按这个先后跑,次序反了 `/console` 会变空:
  1. 看板代码先部署;跑 `schemas/security_console_readonly_role.sql`;设密码(本机跑 `python3 scripts/workbench_role_password.py --role tv_console_ro`,把打出的那句原样贴进 SQL Editor);在 Vercel 加 `CONSOLE_DATABASE_URL`(只配 Production),重新部署。
  2. 打开 `/console`,看到「读库身份 · 只读角色」、各块都有数。
  3. 再跑 `schemas/security_revoke_anon_read_internal_dash_views.sql`,跑完看 `/`、`/board`、`/console` 三页。
  收回之后,Vercel 预览里的 `/console`(没配这个变量)大部分块会是空的,看座舱要看正式网址。给 `/console` 或公开页加、减视图时,两份 SQL 里的名单要一起改(`npm run test:routes` 会比)。
- 公开页只渲染安全聚合数;内部口径只在要登录的 `/console`(两道登录闸见上「路由」),工作台 `/console/workbench` 另有 owner 口令(docs/35)。

## 对外页面的规矩(2026-11-15)
1. **不出现内部叫法。** `/` 和 `/board` 上不许有 ssll、autowriter、馆员、essence、通道、sub_direction,也不许有仓库名、库表名(规则原文在 `config/showcase.ts` 开头)。`/console` 是内部页,保留内部叫法。
   `components/LiveMonitor.tsx` 两边共用且是客户端组件,文件里写的字会进公开页的脚本包,所以它自带的是对外说法,内部叫法由 `/console` 页面传进去。
   检查:`npm run build && npm run check:public`(脚本 `scripts/check-public-wording.mjs`;不联网、不连库。先查源码里会显示的字,再起一个本机临时服务,查 `/`、`/board` 实际发出的 HTML 和脚本)。要加禁用词,改脚本里的 `BANNED`。
   不用记得手动跑:`package.json` 里的 `prebuild` 会在每次 `npm run build` 之前先跑源码那一层(Vercel 部署走的也是 `npm run build`),查到内部叫法构建就失败、不会发出去。成品那一层(HTML 和脚本)仍要构建完手动跑上面那条命令。检查自己的测试:`npm run test:check`。
   「全域阵地」只列库里真有笔记的平台:名单来自 `v_dash_overview.platforms`(`schemas/dashboard_views_v8_platforms.sql`,没跑之前用代码里写的小红书、抖音),中文名在 `config/showcase.ts` 的 `PLATFORM_NAME`。库里没有数据的平台(播客、知乎、今日头条、微博)也在 `BANNED` 里,真接了再放开。
2. **不进搜索引擎。** 三处同一个决定:`app/layout.tsx` 的 robots 元信息(每条路由都有 noindex, nofollow)、`app/robots.ts`(robots.txt 全站 Disallow)、`next.config.mjs` 的 `X-Robots-Tag` 响应头(Vercel 预览域名也带)。
3. **依赖。** 2026-11-17 升到 Next 16.4.6 + React 19.3.1(S-17)。升完 `npm audit --omit=dev` 0 条,`npm audit`(连开发依赖)也是 0 条。升之前(11-15 那次 `npm audit fix` 之后)还剩两条,都挂在 Next 14 上:`next` 那条(critical,11-17 升级前实跑底下 25 个公告,14.2.35 是 14 这条线的最后一版、没有补丁)和 Next 自己带的旧 `postcss` 那条(high,4 个公告,受影响的是 8.5.22 及以下;Next 16.4.6 带的是 8.5.23)。
   升级照 Next 15、16 的官方升级指南做,改的地方:`cookies()`、`searchParams` 改成先 `await`(官方 codemod `next-async-request-api`);`middleware.ts` 改名 `proxy.ts`、函数改名 `proxy`(codemod `middleware-to-proxy`),运行时从 Edge 变成 Node(proxy 不能选 Edge;`lib/auth.ts` 只用 Web Crypto,两边都能跑,升级前后签的会话互认);`app/layout.tsx` 的 `<html>` 加 `data-scroll-behavior="smooth"`(Next 16 换页时默认不再临时关掉平滑滚动,加这个才和以前一样直接跳到顶);`tsconfig.json` 两处是 Next 16 构建时要求的(`jsx: react-jsx`、多 include `.next/dev/types`)。另加了 `app/not-found.tsx`(404 页;当时页面上的字和样式照抄 Next 自带的那一版,12-24 换成了自己的样子,标签标题和缓存头没动),只为把升级带来的两处变化改回去:浏览器标签上的标题(Next 16 下自带 404 页的标题排到了站点标题后面,标签显示成站点标题,现在改回 `404: This page could not be found.`);直接访问 `/_not-found` 或 `/%62oard` 这种编码过的地址时 404 页带 `Cache-Control: s-maxage=31536000`(Next 16 把 404 页做成了静态页,前面要是有共享缓存能存一年,现在改回每次现做、`private, no-store`;代价是 404 页不再是构建好的静态页,每次由服务端现做,看板访问量小,不在意)。
   升级前后在本机各起一份(`next start`)、不连真库对比过,另用两份假的聚合视图数据(一份低于对外展示的下限、一份高于)各比一次。看板自己的路由:`/`、`/board`、`/login`(各种 `next`、`error`)、登录后的 `/console`、`/api/*`、`/robots.txt`、404 页,状态码、`Cache-Control`、`X-Robots-Tag` 一样,`/`、`/board` 上对外展示层算出来的数一样,页面上的字逐字一样;404 页的 HTML 里少了一个原来就不显示的第二个 `<title>`(站点标题)。截图(1280、390 两种宽度,冻住动画)逐像素一样,只差一个走秒的时钟。
   和升级前不一样的地方,都是 Next 16 自己的,都不带登录后才有的数据和内部叫法,`X-Robots-Tag` 照样在:
   - `/console` 没登录时跳登录页的 `Location` 从带域名的绝对地址变成 `/login?next=…` 这样的相对地址(浏览器照样跳,`Cache-Control: no-store` 还在)。`Vary` 头多了一项。
   - 登录闸管得更宽:`/console.rsc`、`/console.segments/…`、`/%63onsole`、`/console%2F`、`/./console` 这类地址以前直接 404,现在也被 `proxy.ts` 拦下、跳登录页(`no-store`)。
   - 带 `RSC: 1` 请求头、地址上没有 `_rsc` 参数的请求,以前直接回页面数据(`private, no-store`),现在先 307 跳到带 `?_rsc` 的同一地址(Next 防缓存串数据的做法,这个跳转不带 `Cache-Control`,按 HTTP 规矩 307 默认不缓存)。浏览器里正常换页总是带 `_rsc`,不受影响。
   - `/_global-error`(Next 16 自带的出错页地址):以前 404、`private, no-store`;现在 500、`Cache-Control: s-maxage=31536000`,内容是 Next 自带的「500: This page couldn't load」,没有 robots 元信息。页面固定、不含任何数据,没有链接指向它。Vercel 预览上(11-17 核)这个地址也回 500,但缓存头是 Vercel 自己给的 `public, max-age=0, must-revalidate`(不会被存一年),`X-Robots-Tag` 照样在。页面真出错时(比如下面那个 `next` 写两遍)还是 500 + `private, no-store`,和以前一样。
   - 带着有效会话发 `OPTIONS /console`:以前照样回整页(200),现在回 400、空内容。
   - 只在 Vercel 上:编码过的公开页地址(`/%62oard` 这类)以前 404,现在 500。Vercel 运行 Next 16 时按字面去找 `pages/%62oard.js`、找不到就抛错(运行日志 `MODULE_NOT_FOUND`),是平台和框架的问题,改不到。回的是 Next 自带的通用出错页,不带数据,`public, max-age=0, must-revalidate`(不缓存),`X-Robots-Tag` 照样在;正常访问和站内链接碰不到这种地址。登录闸不受影响:`/%63onsole` 在 Vercel 上照样跳登录页。
   Vercel 预览上核过(11-17,升级前后两份预览各打一遍):构建通过(Next 16.4.6、Turbopack,Google Fonts 取得到),项目设置的 Node 是 24.x;`/`、`/board`、`/login`、`/login?error=1`、`/robots.txt` 状态码、`Cache-Control`、`X-Robots-Tag`、页面上的字和每一个对外数字都一样;没登录打开 `/console` 跳登录页;普通 404 还是 404,缓存头从 Vercel 给的 `public, max-age=0, must-revalidate` 变成 `private, no-store`(都不缓存);`robots.txt` 内容和缓存头一样,只是 Vercel 上不再是预先生成好的。
   客户端换页时页面不再复用 30 秒内的旧数据(Next 15 起的默认),对实时看板只会更新鲜。
   顺带发现一个升级前就有的小毛病:`/login?next=/a&next=/b`(`next` 写两遍)会 500,因为 `app/login/page.tsx` 的 `sanitizeNext` 只认字符串。升级前后一样,不漏数据、不跳走,升级那次没改(S-17 只管升级、行为不变);11-17 另一个 PR 修了:`next` 不是单个字符串(写了两遍)就当成没给,回 `/console`,和其它不合格的 `next` 一样。
