# 24 · 飞轮总看板(Flywheel Dashboard)落地计划

> ⚠️ **已被 D-226~228 取代**(2026-12):本文的组件清单和页面设计是早期计划,现役路由、组件和取数见 [`dashboard/README.md`](../dashboard/README.md);文中的 LivePresence、`/api/live/presence`、Flywheel 等组件已在 D-234 删除。

> **一句话**:做一个**在线网站**(不是本地脚本),实时照见 **autowriter / Truth Vault / sanshengliubu(及未来去中心化)
> 各板块、各通道、各环节的状态**。两个用途:**对外装逼**(让人一眼看到"这套飞轮活着、在转、有护城河")+
> **对内自监测**(哪条管道卡了、什么在流、哪里红了)。
>
> 本文 = 愿景 + 技术选型 + 数据来源 + 看板内容设计 + 安全 + 分阶段落地 + 部署/域名。配套当前状态见 [docs/22](archive/22-handover-2026-06-05-onboarding-hardened.md)。

---

## 1. 两个用途,一个网站

| 用途 | 受众 | 内容取向 | 访问 |
|---|---|---|---|
| **对外装逼** | 客户 / 投资人 / 合作方 | 漂亮、动感、聚合大数 + "飞轮活着"的可视化;**不露敏感运营细节** | **公开**(自定义域名) |
| **对内自监测** | 你 / 运营 / 维护者 | 各系统/通道/环节的健康、待办队列、最近失败、drill-down | **登录后**(auth-gate) |

→ 同一个站,**两层视图**:公开"态势 hero"页(安全聚合数)+ 登录后"运维"页(细节)。

---

## 2. 技术选型(为什么这套 = 满足"在线服务网站 + 后期自定义域名")

| 决定 | 选 | 为什么 |
|---|---|---|
| 托管 | **Vercel** | 真·托管在线服务;**自定义域名一键加**(Settings→Domains + DNS,免费);连 GitHub 自动部署;有现成 MCP 可代部署 |
| 框架 | **Next.js(App Router)+ React + TypeScript + Tailwind** | 看板标配;Server Components 在**服务端**查库(密钥不进浏览器);SSR/ISR 易做实时感 |
| 数据 | **共享 Supabase**(`kduysqedrclrfevrxiie`) | ⭐ aw/tv/ssll **同一个库、不同 schema**(`autowriter` / `truth_vault` / `public`)——**一个连接照见整个生态** |
| 图表 | recharts / 轻量 SVG | 趋势 + 飞轮活体图 |
| 刷新 | ISR(每 30-60s 重验)或前端轮询;进阶 Supabase Realtime | "活着"的实时感 |

**自定义域名**:Vercel 项目建好后,Settings → Domains 加你的域名(如 `console.fanvalley.xxx`)→ 按提示配一条 DNS CNAME 即可,**后期随时换/加**。

---

## 3. 数据从哪来(关键架构)

三系统共用一个 Supabase,**在 TV 这边建一组只读"看板聚合视图"**(`schemas/dashboard_views_v*.sql`),前端只 `select` 干净视图,不写散落 SQL:

```
飞书(4 项目) → truth_vault(入库/essence/策展/馆员) ─通道1 push→ public(ssll reference_samples / pipeline)
                                                   └通道2 pull→ autowriter(items/版本/正负例/借卡注入)
去中心化(未来) → 预留板块
```

聚合视图(初版构想,落地时按真实列校准):
- `v_dash_overview` — 全局大数(项目/笔记/真爆款/经验卡/馆员借阅累计/essence 进度)。
- `v_dash_tv_projects` — 每项目:笔记/爆款/essence drain/sync_interval/最近 sync。
- `v_dash_channels` — 通道1(synced/pending baokuan、reference_samples)、通道2(馆员调用数、借出卡、缓存命中、最近借阅)。
- `v_dash_aw` — items/batches、正负例池(positive/negative)、最近生成、飞轮注入命中。
- `v_dash_ssll` — reference_samples 数、pipeline 最近运行。
- `v_dash_health` — 各服务/通道"最近活动时间"+ 待标 essence / 待策展 / 最近失败(给"活着"灯 + 告警)。

> 好处:看板逻辑沉在 SQL 视图(在仓里、可 review),前端薄;换前端/加页面都不动数据层。

---

## 4. 看板内容设计(我帮你想的——板块/通道/环节/状态)

### ✦ 开篇视效 / 落地页(`/` · 品牌动态介绍 + 入口)⭐
- **诉求**:进站第一屏是一个**很厉害的动态视效**,介绍公司(BYWOOD 芭梧)和产品;像登录界面,但**不登录也可直接进入公众看板**。
- **信息源**:公司名片 PDF → 抽成 `dashboard/config/brand.ts`(品牌名/标语/增长链路 心智→决策→复利/扶摇 ROC 方法论/为什么越久越值钱/"不是堆人头是结构性复利")。**信息以此为准,设计=动态编排(不照搬名片排版)。**
- **必须动态**:用 framer-motion 编排入场(staggered 逐项淡入上移)+ 背景旋转双飞轮(呼应"数据飞轮·越用越强")+ 流动渐变深底 + BYWOOD 蓝/红配色。后续可加蓝词扫光 / 增长链路连线动画 / 计数。
- **两入口**:① **进入公众看板 →**(`/console`,免登录,主按钮)② **登录**(内部页,Phase 3 接 auth,现为占位)。
- **路由结构**:`/`=开篇视效 · `/console`=公众看板(数据 overview)· 未来 `/internal`=登录后运维页。
- **现状(Phase 0 已落)**:`app/page.tsx`(开篇视效)+ `app/console/page.tsx`(公众看板)+ `config/brand.ts`。动效是 v1,新窗口可在 `npm run dev` 下实时打磨到"很厉害"。


### A. 全局态势 / Hero(公开 · 装逼核心 · **更动态 / 更多数据**)
- **飞轮活体图(动态)**:节点=系统&服务,边=数据流;**数据流沿边流动的脉冲动画**(每发生一次 sync/借卡/生成 → 一道光沿对应边跑),节点按"最近活动"明暗呼吸。一眼"它在转、在流"。用 framer-motion / SVG path 动画。
- **大数 + 计数动画 + 趋势**:不只是静态总数,还有**速度/近况**——今日新增笔记、本周新爆款、今日馆员借阅、生成吞吐;每个大数配 **sparkline 迷你趋势**(count-up 动画)。
- **实时活动流(ticker / feed)**:滚动播报最近事件——"刚刚 · aw 为某项目借了 5 张经验卡"、"NRT_3 同步 25 爆款"、"daily-sync 绿"。让人感觉**活的、在动**。
- **"在线"实时卡(留接口)**:如"**当前在线改稿 N 人**"——现在是 stub,**去中心化分发上线后从同一接口接真数据**(见 §5.5)。
- **"活着"指示灯**:每服务/通道一盏(绿=近活/黄=偏慢/灰=静默)+ "近 1 小时 X 个事件"。
- **专业级观感**:深色 + 渐变 + 动效 + 好排版 + 响应式,适合投屏/对外展示。

### B. Truth Vault 面板(内部)
- 4 项目卡:笔记/爆款/essence drain 进度条/`sync_interval`/最近 sync 时间。
- 数据质量:quarantine 数、(未来)受众不符 flag(L3)。
- cron 健康:最近 `Daily TV sync` 绿/红 + 时间。

### C. 通道面板(内部 + 部分公开)
- **通道1(→ssll)**:baokuan synced/pending、`reference_samples` 总数、最近 push。
- **通道2(→aw)**:馆员调用次数、借出卡数、缓存命中率、最近借阅的项目/时间(= §2 我们刚拉通的那条)。

### D. autowriter 面板(内部)
- items/batches、**正例/负例池**(positive/negative 数)、最近生成、**飞轮注入命中**(借了几张经验卡)。

### E. sanshengliubu 面板(内部)
- `reference_samples`、pipeline 最近运行、vibe_rewriter 是否在用 DB 样本(R-022)。

### F. 去中心化(占位)
- 先放"规划中"卡,预留未来模块接入位。

### G. (内部)管道/告警
- essence 待标、curate 待策展、最近失败的 run、stuck 检测(卡住的队列/超时)。

---

## 5. 安全(必须做对)

1. **Supabase key 只在服务端**(Next.js Server Components / API routes),**绝不进浏览器**。用 anon key 读 `v_dash_*` 聚合视图,**不用 service_role**(D-101)。公开页只渲染服务端算好的安全聚合数。
2. **公开 vs 内部分离**:公开页 = 安全聚合(项目数/燃料/活着信号);内部页(drill-down/原始计数/队列/失败)**走登录**——方案:Vercel 密码保护 或 共享口令 或 Supabase Auth(先用最简单的,后期升 Auth)。
3. **客户数据隔离**:涉及具体投放/受众的细节归内部页;公开页不露单客户敏感数。

---

## 5.5 扩展性 / 留好接口(关键:为去中心化 + 实时指标预留)

诉求:公开页要能**后期插入新数据源/新指标**——比如去中心化分发上线后,看"**当前线上同时多少人在改稿**"。
所以看板**不写死**,而是 **config + 适配器(adapter)驱动**,加新东西 = 加一条注册,不动核心。三个接口:

1. **指标适配器 `MetricAdapter`**(`dashboard/lib/metrics/types.ts`):每块数据 = 一个 adapter(`id / label / scope:"public"|"internal" / fetch() / realtime?`)。`fetch()` 服务端取数,**来源任意**:Supabase 任一 schema、外部 API、**未来去中心化节点上报**。加新指标 = 注册一个 adapter。`scope` 控制公开/内部(公开页只渲染 `scope:"public"` 的)。
2. **飞轮图配置 `FlywheelNode/Edge`**(`dashboard/config/flywheel.ts`):节点/边是**配置**,不是硬编码。**去中心化分发 = 加一个 `status:"planned"` 的节点**(已预放),上线后改 `live` + 绑定 adapter 即出现在活体图里。
3. **实时信号接口 `/api/live/presence`**(`dashboard/app/api/live/presence/route.ts`):**现在是 stub**(返回 `online:0, source:"stub"`),前端"在线改稿"卡显示"规划中"。未来"线上同时多少人改稿"从这里出,实现择一:**Supabase Realtime presence**(改稿会话加 presence)/ **heartbeat 表**(改稿端每 N 秒上报)/ **去中心化节点上报**。**前端组件 + API 契约现在就留好,接数据时不动 UI。**

> 一句话:**"加未来模块"= 注册一个 adapter + 改一行 config + 把 stub API 换成真数据源**,核心和 UI 不动。去中心化/实时在线人数就是按这套接进来。

---

## 6. 分阶段落地

> **2026-10-18 现状（D-119 L-04）**：Phase 0–2 已完成并在 Vercel 上线（18 个 `public.v_dash_*` 聚合视图，D-101）。**Phase 3、4 不做**：没人要。下表留作历史。

| Phase | 目标 | 产出 | 你需要给 |
|---|---|---|---|
| **0 · 骨架(本 PR)** | 仓里有个能部署的 Next.js 站 + **扩展性接口先留好** | `dashboard/`(overview 页查 TV 真实大数 + **adapter 类型 / 飞轮 config / stub 实时接口 `/api/live/presence`**)+ 本计划 | — |
| **1 · 上线 MVP** | **有一个能打开的网址** | 部署到 Vercel + 配 Supabase env;overview 页跑通 | Vercel 账号接入 + Supabase URL/key |
| **2 · 各系统面板** | TV/通道/aw/ssll 详细卡 + 图表 + 聚合视图 | `schemas/dashboard_views_*.sql` + 各面板 | — |
| **3 · 装逼级(动态)** | 飞轮活体图**流动动画** + 计数动画 + sparkline 趋势 + **实时活动 ticker** + 实时在线卡接真数据 + 公开/内部分离 + 美化 | framer-motion hero + activity feed + 接 Realtime/heartbeat + auth-gate | 选 auth + 实时源 |
| **4 · 域名 + 去中心化位** | 自定义域名 + 未来模块占位 + 告警/趋势 | Vercel 加域名 + 占位 + 历史趋势表 | 你的域名 |

---

## 7. 仓库位置 + 部署 + 域名

- **位置**:放 `truth-vault/dashboard/`(TV 是数据基础设施 hub,看板是其上的"视图层";共用 Supabase 连接)。**Vercel 支持从子目录部署**(Root Directory 设 `dashboard`)。后期若要独立成站,可抽出单独仓。
- **部署**:Vercel → New Project → 连 `TangVarie/truth-vault`、Root Directory=`dashboard` → 配 env(`SUPABASE_URL`、`SUPABASE_ANON_KEY`、`DASHBOARD_PASSWORD`,`AUTH_SECRET` 可选、不配就用口令签会话;**不要配 service_role**——看板只读 `v_dash_*` 聚合视图,anon 就够,D-101)→ 自动构建上线。我有 Vercel MCP,可在你接入账号后代部署。
- **域名**:Vercel 项目 Settings → Domains → 加域名 → 配 DNS。后期一键换。

---

## 8. 待你拍板的几个点(我已给默认,确认或改)

> **2026-10-18 已定**：托管 Vercel、位置 `truth-vault/dashboard/`、公开页只露聚合；内部页用 `DASHBOARD_PASSWORD` 口令，不升 Supabase Auth（Phase 3 不做，D-119）。

1. **托管 = Vercel**(默认,最契合"在线网站 + 自定义域名")—— ✅/换?
2. **公开页露多少**:默认只露安全聚合(项目数/燃料/经验卡/活着信号),单客户细节归内部登录页 —— OK?
3. **位置 = `truth-vault/dashboard/`**(默认)还是要**独立新仓**(需把 autowriter 之外的仓加进 scope / 新建仓)?
4. **内部页 auth**:先用 Vercel 密码保护(最省),后期升 Supabase Auth —— OK?

---

## 9. 接力(开新窗口从这里直接继续)⭐

**🆕 Phase 1 后端已就绪(2026-06-06 · 分支 `claude/focused-curie-hBGXn`)**:
- **数据改走 `public` 安全聚合视图**(不再 service_role 直连 truth_vault):新建 `public.v_dash_overview`
  (`schemas/dashboard_views_v1.sql`,`security_invoker=false` 以 owner 读 RLS-on 的 truth_vault、**只吐安全大数**,
  `GRANT SELECT` 给 anon)——**已 apply prod**。看板(`lib/supabase.ts` + `app/console/page.tsx`)改用
  **最小权限 anon key**(服务端 only)只读这一个视图,`/console` 改 `force-dynamic` 永远显实时真值。
- **数据路径已实测**:`SET ROLE anon → select v_dash_overview` = 项目 4 / 笔记 2478 / 真爆款 96 / 卡 97 / essence 1192;`npm run build` 绿。
- **只差最后一步(必须在 Vercel 网站做)**:本执行环境**网络策略封了 vercel.com + 无 Vercel token**,无法代部署。
  你来:Vercel → Add New → Project → Import `TangVarie/truth-vault` → **Root Directory=`dashboard`** →
  env 加 `SUPABASE_URL` + `SUPABASE_ANON_KEY` + `DASHBOARD_PASSWORD`(`AUTH_SECRET` 可选;不配口令 `/console` 一律登录失败)→ Deploy(生产分支设为本分支,或先把本分支合进 main)。
- ⚠️ **安全发现(待处理 · 见 §5)**:共享库 `public` schema(三生六部)当前 **RLS-off 且 anon 可读**
  (`reference_samples`/`projects`/`pipeline_runs`/`outputs`/`stage_logs`,Supabase 安全 linter **ERROR** 级)。
  故 anon key 仍属敏感:**只服务端用、勿提交进 git/勿发浏览器**。根治 = 给 ssll 的 public 表开 RLS
  (属 ssll 域,改前确认不破坏 ssll 自身读路径)。看板用聚合视图 + 服务端 anon 已把暴露面收到最小。

**已完成(Phase 0,在 PR #69,未合并)**:
- 本计划 `docs/24` + `dashboard/` 骨架(Next.js14 + Tailwind + 服务端查 Supabase)。
- overview 页**已查 TV 真实大数**(项目 4 / 笔记 2478 / 真爆款 96 / 经验卡 87 / 馆员借阅)+ 系统活着灯(config 驱动)。
- **扩展接口已留成代码**:`lib/metrics/types.ts`(MetricAdapter/FlywheelNode/LiveSignal)· `config/flywheel.ts`(节点边,去中心化预放 `planned`)· `app/api/live/presence/route.ts`(实时在线 stub)· `components/LivePresence.tsx`(轮询实时卡)。

**关键上下文(新窗口必读)**:
- 三系统(aw/tv/ssll)**共用一个 Supabase**:`kduysqedrclrfevrxiie`,schema 分别 `autowriter` / `truth_vault` / `public`。一个连接照见全生态。
- 看板 = **config + adapter 驱动**:加新数据源/新指标 = 注册 adapter + 改一行 config + 换 stub 数据源,核心/UI 不动(§5.5)。
- "**在线同时多少人改稿**"等去中心化实时指标:`/api/live/presence` 接口 + `LivePresence` 组件已就位(现 stub→"规划中");接真数据 = 把 stub 换成 Supabase Realtime presence / heartbeat 表 / 节点上报,**前端不动**。
- 本地跑:`cd dashboard && npm install && cp .env.example .env.local`(填 Supabase URL/key)`&& npm run dev`。

**待拍板(见 §8,已给默认)**:① 托管 Vercel ② 公开页露多少 ③ 位置 `truth-vault/dashboard/` vs 独立仓 ④ 内部页 auth。

> **2026-10-18**：下面三条都已过时。1、2 已做完；3（Phase 3）不做（D-119）。env 以 §7 为准，**不要配 service_role**。

**下一步三选一**(历史):
1. **部署上线 MVP**(最快见网址)→ 需:接入 Vercel 账号 + `SUPABASE_ANON_KEY` 与 `DASHBOARD_PASSWORD`(配进 Vercel env)。有 Vercel MCP 可代部署。
2. **写 Phase 2 聚合视图**(`truth-vault/schemas/dashboard_views_*.sql`:aw/ssll/通道真实数据)→ 部署后满屏数据。
3. **Phase 3 装逼级动效**(飞轮流动动画 framer-motion + 活动 ticker + 实时卡接真数据)。

**装逼级动效(framer-motion / SVG path 动画)= Phase 3**,Phase 0 骨架先把数据接口和结构搭好、部署 MVP 保持轻。

---

_本计划 2026-06-05。本 PR(#69)落 Phase 0(骨架 + 计划 + 扩展接口);Phase 1 上线需接入 Vercel + 给 Supabase key。_
