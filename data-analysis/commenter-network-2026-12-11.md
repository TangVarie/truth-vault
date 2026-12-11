> 2026-12-11 · I-41 铺评网络重跑（只读，D-203 ⑪）。在视图 `v_commenter_network`（`notes_v1_38`）上，照 D-203 ⑪ 定的四步把 12-01 的预览重跑一遍。只用 Supabase 只读 SELECT，每句都包在只读事务里、跑完回滚；没有改库，没有花模型钱，0 元。文中只有计数、比例、OR 和项目代号，没有帖子 id、账号或评论人编号、昵称、原文。

# I-41 读数：一档的效应是不是铺评网络带起来的

**问的是什么**：W-64 的一档（本项目 ≥7 天前爆过的号）爆的机会约是别的号的 2.3 倍，几乎全靠 NUC_phase1、NRT_phase2、NRT_phase3 三个项目撑着。这三个项目每篇帖记了一个「随贴评论素人」编号，编号和本项目的发帖号是同一套。要分清：一档的帖爆得多，是号本身，还是因为给它铺评的是同一张网里爆过的号。

---

## 1) 结论先说

- **不是铺评网络，是号本身（仍只是相关）。** 照 D-203 ⑪ 的读法：
  - 在同一个评论号内比，一档对爆还是 2.69 倍 [1.52, 4.76]，没缩到 1 附近；
  - 结果换成「阅读过本项目中位数」，一档 3.12 倍 [2.00, 4.87]，同一个评论号内 2.61 倍 [1.61, 4.23]，也还在。
- **评论号之前爆过，本身不加分**：1.10 [0.66, 1.81]。这种评论号在一档的帖上更多（25% 对 11%），但按它分层以后一档还是 2.68。
- **和 12-01 预览的结论一样。** 这三个项目 12-01 以后没有新帖，档、阅读、编号都没改。①②④ 的数和预览一样；「同一个评论号内」两个数比预览低一点（爆 2.81 → 2.69，阅读 2.69 → 2.61），因为预览把没有编号的帖按项目也算成了一层，这次拿掉了。读法不变。
- **一档那句不用改**（W-64 §3「已验证账号名单」和写作台的一档）。

---

## 2) 跑了什么

- 日期：2026-12-11。
- 读的东西：视图 `truth_vault.v_commenter_network`（v1_38，12-08 跑的），阅读数从 `truth_vault.notes.reads` 按帖连过来。别的都没用。
- 四步（D-203 ⑪）：
  - ① 复现 W-64 的一档 OR，只算有定级的帖；
  - ② 按「评论号之前爆没爆」分层，看一档还剩多少，再看「评论号之前爆过」自己有没有作用；
  - ③ 在同一个评论号内比（一档、非一档两边都有帖的评论号）；
  - ④ 结果换成「阅读过本项目中位数」，重做 ① 和 ③。
- 只读，0 元。SQL 在附录，照抄就能重跑。

---

## 3) 范围和为什么

- **只用 NUC_phase1、NRT_phase2、NRT_phase3。** 这三个项目的编号 93–96% 对得上本项目的发帖号。
- **HXZ_FB、HXZ_QD 不用。** 编号只有约 57% 对得上发帖号，网络不全（D-203 ⑪、视图注释）。它们在视图里各 192 / 202 篇，有定级的一档只有 2 / 0 篇，也撑不起分析。
- **只在同一个项目里对号。** 编号是每张飞书表自己的（D-170 ④），跨项目同一个数不是同一个人。

| 项目 | 视图里的帖 | 有定级 | 一档（有定级） | 带编号 | 编号认不了 | 编号对得上发帖号 | 有定级且有阅读 |
|---|---|---|---|---|---|---|---|
| NRT_phase2 | 499 | 393 | 42 | 460 | 12 | 93% | 319 |
| NRT_phase3 | 598 | 553 | 25 | 579 | 4 | 93% | 530 |
| NUC_phase1 | 657 | 577 | 46 | 629 | 13 | 96% | 559 |
| 合计 | 1,754 | 1,523 | 113 | 1,668 | 29 | — | 1,408 |
| HXZ_FB（不用） | 192 | 146 | 2 | 152 | 0 | 57% | 141 |
| HXZ_QD（不用） | 202 | 144 | 0 | 154 | 0 | 57% | 141 |

- 有定级的 1,523 篇里有 1 篇（NRT_phase2）没有发布日期或发帖号，判不了是不是一档，不算。分析用 1,522 篇。
- 每篇最多一个编号，视图里没有一篇带两个。所以「同一个评论号内」每篇只进一层。
- 编号认不了的 29 篇，就是 v1_31 删掉的那 29 条假评论（D-203 ⑪）。按没有编号算。
- 「对得上」的分母含认不了的编号，和 D-203 的 93–96% / 57% 同一个算法。

---

## 4) 口径

- **爆**：爆或大爆 = 1，趴 = 0。风控、评估中、预备、未知不计入（W-64「口径」；视图的 `hit`）。
- **一档**：发帖号在本项目有一篇 ≥7 天前发布、今天定级为爆或大爆的笔记。≥7 天 = 北京日 ≤ 本篇 − 7，含第 7 天（W-64 §3「已验证账号名单」；视图的 `poster_prior_hit_7d`）。
- **评论号之前爆过**：这篇的评论号在本项目当过发帖号，而且有一篇 ≥7 天前发的爆 / 大爆。和一档同一条规则，只是把发帖号换成评论号（D-203 ⑪「之前爆过沿用写作台 / W-64」；视图的 `code_prior_hit_7d`）。
- **阅读过中位数**：阅读数严格大于本项目中位数。中位数按项目算，算在「有定级、有阅读、判得了一档」的那批帖里。W-64 没写中位数在哪批帖里算，这里沿用 12-01 预览的算法。
- **日期**：北京日 = (publish_time + 8h)::date（W-64「日期」；视图同）。
- **方法**：
  - 粗 OR：三个项目合在一起，不分层。95% CI 用 Woolf 对数法。12-01 预览报的就是这个。
  - 分层 OR：Mantel-Haenszel。95% CI 用 RGB（Robins-Breslow-Greenland），同 W-64。只有比的两组都有帖的层才算进去。
  - 同一个评论号内：层 = 项目 × 评论号。
- **同一个评论号内比的是什么**：拿同一个铺评号去比，它铺评的一档帖和非一档帖。如果一档的效应来自「爆过的号互相铺评」这张网，在同一个评论号里就该没了。

---

## 5) 一张表

### A. 合计（三个项目）

| 分析 | 比的一组 | 对照组 | OR [95% CI] | 12-01 预览 |
|---|---|---|---|---|
| ① 一档 → 爆，粗 OR（Woolf） | 一档 113 篇，27 爆（23.9%） | 非一档 1,409 篇，144 爆（10.2%） | 2.76 [1.73, 4.39] | 2.76 [1.73, 4.39] |
| ① 同上，按项目分层（MH，W-64 的做法） | 同上 | 同上 | 2.68 [1.67, 4.30] | 没报 |
| ② 一档 → 爆，按项目 × 评论号之前爆没爆分层（没编号的另成一层，7 层） | 一档 113 篇，27 爆 | 非一档 1,409 篇，144 爆 | 2.68 [1.64, 4.36] | 2.68 |
| ② 同上，只算有编号的帖（6 层） | 一档 110 篇，25 爆 | 非一档 1,358 篇，133 爆 | 2.57 [1.56, 4.24] | 没报 |
| ② 评论号之前爆过 → 爆（层 = 项目 × 是不是一档，只算有编号的帖） | 评论号之前爆过 170 篇，22 爆（12.9%） | 没爆过 1,298 篇，136 爆（10.5%） | 1.10 [0.66, 1.81] | 1.10 [0.66, 1.81] |
| ③ 一档 → 爆，同一个评论号内（54 层） | 一档 106 篇，25 爆 | 非一档 669 篇，75 爆 | 2.69 [1.52, 4.76] | 2.81 [1.61, 4.90] |
| ④ 一档 → 阅读过中位数，粗 OR（Woolf） | 一档 108 篇，80 篇过（74%） | 非一档 1,300 篇，621 篇过（48%） | 3.12 [2.00, 4.87] | 3.12 |
| ④ 同上，按项目分层（MH） | 同上 | 同上 | 3.16 [2.02, 4.93] | 没报 |
| ④ 一档 → 阅读过中位数，同一个评论号内（51 层） | 一档 102 篇，74 篇过 | 非一档 617 篇，294 篇过 | 2.61 [1.61, 4.23] | 2.69 [1.66, 4.36] |

- 有编号的帖里，评论号之前爆过的：一档 110 篇里 27 篇（25%），非一档 1,358 篇里 143 篇（11%）。和预览一样。
- ③ ④ 的「同一个评论号内」只数进了 MH 的层里的帖，所以篇数比 ① 少。

### B. 各项目

| 项目 | 一档（篇 / 爆） | 非一档（篇 / 爆） | ① 粗 OR | ② 分层 MH | ② 评论号之前爆过 | ③ 同一个评论号内（层数） | ④ 阅读 粗 OR | ④ 阅读 同一个评论号内（层数） |
|---|---|---|---|---|---|---|---|---|
| NRT_phase2 | 42 / 9 | 350 / 33 | 2.62 [1.15, 5.95] | 2.92 [1.24, 6.89] | 0.78 [0.25, 2.42] | 2.28 [0.73, 7.10]（21） | 3.64 [1.66, 7.99] | 2.20 [0.90, 5.39]（18） |
| NRT_phase3 | 25 / 3 | 528 / 41 | 1.62 [0.47, 5.64] | 1.83 [0.52, 6.45] | 0.21 [0.03, 1.53] | 3.17 [0.66, 15.36]（17） | 12.60 [2.94, 54.00] | 12.09 [2.54, 57.62]（17） |
| NUC_phase1 | 46 / 15 | 531 / 70 | 3.19 [1.64, 6.20] | 2.83 [1.44, 5.59] | 1.82 [0.98, 3.39] | 2.79 [1.35, 5.77]（16） | 1.79 [0.96, 3.35] | 1.66 [0.85, 3.24]（16） |

- 一档对爆、对阅读，三个项目都大于 1；同一个评论号内也是 3/3。
- 单看一个项目，不少 CI 跨 1。同一个评论号内对爆，只有 NUC_phase1 自己的 CI 不跨 1，NRT_phase2、NRT_phase3 自己都分不出；对阅读，同一个评论号内只有 NRT_phase3 自己不跨 1。结论靠的是三个项目合起来、方向一致。
- 「评论号之前爆过」三个项目方向不一致：NUC_phase1 1.82，两个 NRT 都小于 1。合起来是 1.10。

---

## 6) 和 12-01 预览比

- **数据没变。** 这三个项目 12-01 以后没有新帖。audit_log 里 12-01 以后档、阅读、编号都是 0 行改动，所以也没有后来才补的定级；最后一次改到它们是 11-30 v1_36 写进编号（1,697 篇）。所以 ① 的计数（113 / 27、1,409 / 144）和预览一样。
- **视图和预览内联跑的 SELECT 给的是同一批数。** ①、②（2.68）、评论号之前爆过（1.10 [0.66, 1.81]）、④ 粗 OR（3.12）、25% 对 11%，都和预览一样。
- **差在「同一个评论号内」的分层。**
  - 预览按「项目 × 评论号」分组时，编号为空的帖也被归成了一组（GROUP BY 把空值当一组）。在 NRT_phase2 这多出一层：没编号的一档 3 篇里 2 爆，非一档 29 篇里 7 爆。
  - 这一层不是「同一个评论号」，这次拿掉了。
  - 拿掉以后：爆 2.81 [1.61, 4.90] → 2.69 [1.52, 4.76]；阅读 2.69 [1.66, 4.36] → 2.61 [1.61, 4.23]。
  - 附录 ③ ④ 留了预览的算法，跑出来就是预览那两个数。
- **② 的「分层」预览只报了 2.68，没写层怎么分。** 这次按「项目 × {评论号之前爆过 / 没爆过 / 没有编号}」分，正好是 2.68 [1.64, 4.36]。只算有编号的帖是 2.57 [1.56, 4.24]。另外，① 按项目分层（W-64 的做法）碰巧也是 2.68 [1.67, 4.30]。
- **读法没变。** 预览写「不是铺评网络，是号本身」，这次一样。

---

## 7) 结论，和对一档那句的含义

- 照 D-203 ⑪ 的读法：
  - 同一个评论号内，一档对爆 2.69 [1.52, 4.76]，没缩到 1 附近；
  - 换成阅读过中位数，一档 3.12 [2.00, 4.87]，同一个评论号内 2.61 [1.61, 4.23]，也还在；
  - → **不是铺评网络带起来的，是号本身。仍只是相关。**
- 「评论号之前爆过」自己没有作用（1.10 [0.66, 1.81]）。给一档的帖铺评的，更常是爆过的号；但一档的效应不是从这里来的。
- 阅读这一条要紧。爆在这些项目里是一条评论数线，铺评会直接把评论加进结果（W-64「口径」）。阅读不含我方的评论。一档的帖阅读过中位数的也多（74% 对 48%），说明一档的帖确实被更多人看了，不只是评论多。
- **W-64 一档那句和写作台的一档：不用改。** D-203 ⑪ 定的是：只有查出是铺评网络时才改。那句原来的限制照旧：
  - 只在这三个项目验证过；
  - 是账号底子的信号，不保证这个号发什么都会爆；
  - 不是因果。

---

## 8) 限制

- **只在同一个项目里对号。** 编号是每张表自己的，跨项目的号对不上；要等主页链接哈希那一半（11-30 推迟）。同一个人在别的项目给这个号铺过评，这里看不到。
- **每篇只记了一个铺评号。** 看到的是派去铺评的那一个号，不是这篇的全部评论人。
- **定级晚。** 「之前爆过」用的是今天的档，库里没有定级时间。定级晚的爆可能漏进 7 天的滞后里（同 W-64、视图注释）。一档和「评论号之前爆过」都有这个问题。
- **只是相关。** 没有粉丝数、操作人，分不开是号本身好还是操作人好（W-64 §5）。
- **CI 偏窄。** RGB 把每篇当独立的，可同一个号的帖不独立，真实的 CI 会宽一些。合计的下界离 1 还有距离（1.52、1.61），宽一点也不改读法；单个项目的数本来就分不出。
- **阅读不全。** NRT_phase2 有定级的 393 篇里只有 319 篇有阅读数（81%），另两个项目约 96–97%。
- **样本小。** 一档有定级的只有 113 篇、27 爆；同一个评论号内进了 MH 的一档只有 106 篇、25 爆。
- **只有三个老项目。** 都是 B 族按需项目，12-01 以后没有新帖、档和阅读没改过。结论只代表这三个项目。

---

## 附录：SQL（只读，照抄能重跑）

- 每段单独跑。视图只给 service_role，要用 service_role 的连接（Supabase SQL editor 或 MCP）。
- 想确保不写库，就包在 `BEGIN READ ONLY;` 和 `ROLLBACK;` 中间跑（这次就是这么跑的）。
- 只出计数、OR 和项目代号，不出帖子 id 和编号。

### ⓪ 范围和底数（第 3 节的表）

```sql
-- ⓪ 范围和底数：视图里每个项目多少篇、有定级的、一档的、带编号的、编号对得上本项目发帖号的比例。
--    HXZ_FB / HXZ_QD 也列出来，只为看「对得上」那一列；分析不用它们。
WITH nt AS (
    SELECT v.note_id, v.project_id, v.hit, v.poster_prior_hit_7d AS ex,
           count(v.commenter_code)                  AS n_codes,
           bool_or(v.code_unusable)                 AS unusable,
           bool_or(v.code_posts_in_project > 0)     AS code_matches_poster,
           max(n.reads)                             AS reads
    FROM truth_vault.v_commenter_network v
    JOIN truth_vault.notes n ON n.note_id = v.note_id
    GROUP BY v.note_id, v.project_id, v.hit, v.poster_prior_hit_7d
)
SELECT project_id,
       count(*)                                                   AS notes,
       count(*) FILTER (WHERE hit IS NOT NULL)                    AS rated,
       count(*) FILTER (WHERE ex)                                 AS yidang_all,
       count(*) FILTER (WHERE ex AND hit IS NOT NULL)             AS yidang_rated,
       count(*) FILTER (WHERE hit IS NOT NULL AND ex IS NULL)     AS rated_no_date_or_account,
       count(*) FILTER (WHERE n_codes > 0)                        AS notes_with_code,
       max(n_codes)                                               AS max_codes_per_note,
       count(*) FILTER (WHERE unusable)                           AS notes_unusable_code,
       -- 分母含认不了的编号（同 D-203 的 93–96% / 57%）
       round(100.0 * count(*) FILTER (WHERE code_matches_poster) / nullif(count(*) FILTER (WHERE n_codes > 0 OR unusable), 0)) AS pct_code_is_a_poster,
       count(*) FILTER (WHERE hit IS NOT NULL AND reads IS NOT NULL) AS rated_with_reads
FROM nt
GROUP BY project_id
ORDER BY project_id;
```

### ① 一档 OR

```sql
-- ① 一档 OR：只算有定级的帖（爆 / 大爆 = 1，趴 = 0），一篇一行。
--    每个项目和合计给粗 OR（Woolf 对数法 95% CI）；合计另给按项目分层的 MH OR（RGB 95% CI，同 W-64）。
WITH nt AS (
    SELECT DISTINCT note_id, project_id, hit, poster_prior_hit_7d AS ex
    FROM truth_vault.v_commenter_network
    WHERE project_id IN ('NUC_phase1', 'NRT_phase2', 'NRT_phase3')
      AND hit IS NOT NULL AND poster_prior_hit_7d IS NOT NULL
),
t AS (
    SELECT project_id AS stratum,
           count(*) FILTER (WHERE ex AND hit = 1)::numeric     AS a,
           count(*) FILTER (WHERE ex AND hit = 0)::numeric     AS b,
           count(*) FILTER (WHERE NOT ex AND hit = 1)::numeric AS c,
           count(*) FILTER (WHERE NOT ex AND hit = 0)::numeric AS d
    FROM nt GROUP BY project_id
),
crude AS (
    SELECT coalesce(stratum, '合计') AS grp, sum(a) a, sum(b) b, sum(c) c, sum(d) d
    FROM t GROUP BY ROLLUP (stratum)
),
mh AS (
    SELECT sum(a*d/n) r, sum(b*c/n) s,
           sum((a+d)/n * a*d/n) pr, sum((a+d)/n * b*c/n + (b+c)/n * a*d/n) psqr, sum((b+c)/n * b*c/n) qs
    FROM (SELECT *, a+b+c+d AS n FROM t) x
    WHERE a+b > 0 AND c+d > 0
)
SELECT grp, a+b AS yidang_n, a AS yidang_hits, c+d AS other_n, c AS other_hits,
       round(a*d/(b*c), 2) AS or_crude,
       round(exp(ln(a*d/(b*c)) - 1.96*sqrt(1/a+1/b+1/c+1/d)), 2) AS lo,
       round(exp(ln(a*d/(b*c)) + 1.96*sqrt(1/a+1/b+1/c+1/d)), 2) AS hi,
       CASE WHEN grp = '合计' THEN round(r/s, 2) END AS or_mh_by_project,
       CASE WHEN grp = '合计' THEN round(exp(ln(r/s) - 1.96*sqrt(pr/(2*r*r) + psqr/(2*r*s) + qs/(2*s*s))), 2) END AS mh_lo,
       CASE WHEN grp = '合计' THEN round(exp(ln(r/s) + 1.96*sqrt(pr/(2*r*r) + psqr/(2*r*s) + qs/(2*s*s))), 2) END AS mh_hi
FROM crude CROSS JOIN mh
ORDER BY grp = '合计', grp;
```

### ② 按评论号之前爆没爆分层，和「评论号之前爆过」自己的 OR

```sql
-- ② 按「评论号之前爆没爆」分层。评论号之前爆过 = 这篇的评论号在本项目有一篇 ≥7 天前发的爆 / 大爆（视图的 code_prior_hit_7d，
--    和一档同一条规则）。层 = 项目 × {评论号之前爆过 / 评论号之前没爆过 / 没有能用的编号}。
--    第一组：一档的 MH OR（分层）；第二组：同样分层、但只算有编号的帖；第三组：「评论号之前爆过」自己的 MH OR
--    （只算有编号的帖，层 = 项目 × 是不是一档）。CI 都是 RGB 95%。
WITH nt AS (
    SELECT note_id, project_id, hit, poster_prior_hit_7d AS ex,
           bool_or(commenter_code IS NOT NULL)         AS has_code,
           coalesce(bool_or(code_prior_hit_7d), false) AS cph
    FROM truth_vault.v_commenter_network
    WHERE project_id IN ('NUC_phase1', 'NRT_phase2', 'NRT_phase3')
      AND hit IS NOT NULL AND poster_prior_hit_7d IS NOT NULL
    GROUP BY note_id, project_id, hit, poster_prior_hit_7d
),
lab AS (
    SELECT nt.*, CASE WHEN NOT has_code THEN '无编号' WHEN cph THEN '评论号之前爆过' ELSE '评论号之前没爆过' END AS layer
    FROM nt
),
cells AS (   -- analysis, 项目, 层, 暴露, 结果
    SELECT '1 一档｜分层（含无编号层）' AS analysis, project_id, layer AS stratum, ex AS e, hit FROM lab
    UNION ALL
    SELECT '2 一档｜分层（只算有编号）', project_id, layer, ex, hit FROM lab WHERE has_code
    UNION ALL
    SELECT '3 评论号之前爆过｜按是不是一档分层', project_id, ex::text, cph, hit FROM lab WHERE has_code
),
t AS (
    SELECT analysis, g.grp, project_id || '/' || stratum AS stratum,
           count(*) FILTER (WHERE e AND hit = 1)::numeric     AS a,
           count(*) FILTER (WHERE e AND hit = 0)::numeric     AS b,
           count(*) FILTER (WHERE NOT e AND hit = 1)::numeric AS c,
           count(*) FILTER (WHERE NOT e AND hit = 0)::numeric AS d
    FROM cells CROSS JOIN LATERAL (VALUES (project_id), ('合计')) AS g(grp)
    GROUP BY analysis, g.grp, project_id, stratum
),
m AS (
    SELECT analysis, grp, count(*) FILTER (WHERE a+b > 0 AND c+d > 0) AS strata_both,
           sum(a) a, sum(b) b, sum(c) c, sum(d) d,
           sum(a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) r, sum(b*c/n) FILTER (WHERE a+b > 0 AND c+d > 0) s,
           sum((a+d)/n * a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) pr,
           sum((a+d)/n * b*c/n + (b+c)/n * a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) psqr,
           sum((b+c)/n * b*c/n) FILTER (WHERE a+b > 0 AND c+d > 0) qs
    FROM (SELECT *, a+b+c+d AS n FROM t) x
    GROUP BY analysis, grp
)
SELECT analysis, grp, strata_both, a+b AS exposed_n, a AS exposed_hits, c+d AS unexposed_n, c AS unexposed_hits,
       round(r/s, 2) AS or_mh,
       round(exp(ln(r/s) - 1.96*sqrt(pr/(2*r*r) + psqr/(2*r*s) + qs/(2*s*s))), 2) AS lo,
       round(exp(ln(r/s) + 1.96*sqrt(pr/(2*r*r) + psqr/(2*r*s) + qs/(2*s*s))), 2) AS hi
FROM m
ORDER BY analysis, grp = '合计', grp;
```

### ②附 评论号之前爆过的占几成

```sql
-- ②附：有编号的帖里，评论号之前爆过的占几成（一档 / 非一档分开）
WITH nt AS (
    SELECT note_id, project_id, hit, poster_prior_hit_7d AS ex,
           bool_or(commenter_code IS NOT NULL)         AS has_code,
           coalesce(bool_or(code_prior_hit_7d), false) AS cph
    FROM truth_vault.v_commenter_network
    WHERE project_id IN ('NUC_phase1', 'NRT_phase2', 'NRT_phase3')
      AND hit IS NOT NULL AND poster_prior_hit_7d IS NOT NULL
    GROUP BY note_id, project_id, hit, poster_prior_hit_7d
)
SELECT coalesce(project_id, '合计') AS grp,
       count(*) FILTER (WHERE NOT has_code)                    AS no_code_notes,
       count(*) FILTER (WHERE has_code AND ex)                 AS yidang_with_code,
       count(*) FILTER (WHERE has_code AND ex AND cph)         AS yidang_cph,
       count(*) FILTER (WHERE has_code AND NOT ex)             AS other_with_code,
       count(*) FILTER (WHERE has_code AND NOT ex AND cph)     AS other_cph,
       count(*) FILTER (WHERE cph)                             AS cph_notes,
       count(*) FILTER (WHERE cph AND hit = 1)                 AS cph_hits,
       count(*) FILTER (WHERE has_code AND NOT cph)            AS noncph_notes,
       count(*) FILTER (WHERE has_code AND NOT cph AND hit = 1) AS noncph_hits
FROM nt GROUP BY ROLLUP (project_id) ORDER BY project_id IS NULL, project_id;
```

### ③ 同一个评论号内

```sql
-- ③ 同一个评论号内比：层 = 项目 × 评论号（视图一行一篇 × 一个编号；三个项目里每篇最多一个编号）。
--    只有一档、非一档两边都有的层进 MH；CI 是 RGB 95%。
--    第二组是 12-01 预览的算法：编号为空的帖按项目也算成一层（GROUP BY 把 NULL 归成一组），留着对照用。
WITH v AS (
    SELECT project_id, commenter_code, hit, poster_prior_hit_7d AS ex
    FROM truth_vault.v_commenter_network
    WHERE project_id IN ('NUC_phase1', 'NRT_phase2', 'NRT_phase3')
      AND hit IS NOT NULL AND poster_prior_hit_7d IS NOT NULL
),
cells AS (
    SELECT '1 同一个评论号内' AS analysis, project_id, commenter_code AS stratum, ex AS e, hit FROM v WHERE commenter_code IS NOT NULL
    UNION ALL
    SELECT '2 12-01 预览的算法（无编号也算一层）', project_id, commenter_code, ex, hit FROM v
),
t AS (
    SELECT analysis, g.grp,
           count(*) FILTER (WHERE e AND hit = 1)::numeric     AS a,
           count(*) FILTER (WHERE e AND hit = 0)::numeric     AS b,
           count(*) FILTER (WHERE NOT e AND hit = 1)::numeric AS c,
           count(*) FILTER (WHERE NOT e AND hit = 0)::numeric AS d
    FROM cells CROSS JOIN LATERAL (VALUES (project_id), ('合计')) AS g(grp)
    GROUP BY analysis, g.grp, project_id, stratum
),
m AS (
    SELECT analysis, grp, count(*) FILTER (WHERE a+b > 0 AND c+d > 0) AS strata_both,
           sum(a+b) FILTER (WHERE a+b > 0 AND c+d > 0) AS exposed_n, sum(a) FILTER (WHERE a+b > 0 AND c+d > 0) AS exposed_hits,
           sum(c+d) FILTER (WHERE a+b > 0 AND c+d > 0) AS unexposed_n, sum(c) FILTER (WHERE a+b > 0 AND c+d > 0) AS unexposed_hits,
           sum(a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) r, sum(b*c/n) FILTER (WHERE a+b > 0 AND c+d > 0) s,
           sum((a+d)/n * a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) pr,
           sum((a+d)/n * b*c/n + (b+c)/n * a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) psqr,
           sum((b+c)/n * b*c/n) FILTER (WHERE a+b > 0 AND c+d > 0) qs
    FROM (SELECT *, a+b+c+d AS n FROM t) x
    GROUP BY analysis, grp
)
SELECT analysis, grp, strata_both, exposed_n, exposed_hits, unexposed_n, unexposed_hits,
       round(r/s, 2) AS or_mh,
       round(exp(ln(r/s) - 1.96*sqrt(pr/(2*r*r) + psqr/(2*r*s) + qs/(2*s*s))), 2) AS lo,
       round(exp(ln(r/s) + 1.96*sqrt(pr/(2*r*r) + psqr/(2*r*s) + qs/(2*s*s))), 2) AS hi
FROM m
ORDER BY analysis, grp = '合计', grp;
```

### ④ 结果换成阅读过中位数

```sql
-- ④ 结果换成「阅读过本项目中位数」：只算有定级、有阅读数的帖；中位数在同一批帖里按项目算（percentile_cont 0.5），
--    严格大于中位数算 1。做 ①（粗 OR 用 Woolf；合计另给按项目分层的 MH）和 ③（同一个评论号内的 MH；
--    另列 12-01 预览的算法：编号为空的帖按项目也算一层）。
WITH base AS (
    SELECT v.note_id, v.project_id, v.commenter_code, v.poster_prior_hit_7d AS ex, n.reads
    FROM truth_vault.v_commenter_network v
    JOIN truth_vault.notes n ON n.note_id = v.note_id
    WHERE v.project_id IN ('NUC_phase1', 'NRT_phase2', 'NRT_phase3')
      AND v.hit IS NOT NULL AND v.poster_prior_hit_7d IS NOT NULL AND n.reads IS NOT NULL
),
med AS (   -- 一篇只算一次
    SELECT project_id, percentile_cont(0.5) WITHIN GROUP (ORDER BY reads) AS m
    FROM (SELECT DISTINCT note_id, project_id, reads FROM base) x GROUP BY project_id
),
v AS (
    SELECT b.note_id, b.project_id, b.commenter_code, b.ex, (b.reads > med.m)::int AS y
    FROM base b JOIN med USING (project_id)
),
cells AS (
    SELECT '1 一档（按项目分层）' AS analysis, project_id, project_id AS stratum, ex AS e, y
    FROM (SELECT DISTINCT note_id, project_id, ex, y FROM v) x
    UNION ALL
    SELECT '2 同一个评论号内', project_id, commenter_code, ex, y FROM v WHERE commenter_code IS NOT NULL
    UNION ALL
    SELECT '3 12-01 预览的算法（无编号也算一层）', project_id, commenter_code, ex, y FROM v
),
t AS (
    SELECT analysis, g.grp,
           count(*) FILTER (WHERE e AND y = 1)::numeric     AS a,
           count(*) FILTER (WHERE e AND y = 0)::numeric     AS b,
           count(*) FILTER (WHERE NOT e AND y = 1)::numeric AS c,
           count(*) FILTER (WHERE NOT e AND y = 0)::numeric AS d
    FROM cells CROSS JOIN LATERAL (VALUES (project_id), ('合计')) AS g(grp)
    GROUP BY analysis, g.grp, project_id, stratum
),
m AS (
    SELECT analysis, grp, count(*) FILTER (WHERE a+b > 0 AND c+d > 0) AS strata_both,
           sum(a+b) FILTER (WHERE a+b > 0 AND c+d > 0) AS exposed_n, sum(a) FILTER (WHERE a+b > 0 AND c+d > 0) AS exposed_above,
           sum(c+d) FILTER (WHERE a+b > 0 AND c+d > 0) AS unexposed_n, sum(c) FILTER (WHERE a+b > 0 AND c+d > 0) AS unexposed_above,
           sum(a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) r, sum(b*c/n) FILTER (WHERE a+b > 0 AND c+d > 0) s,
           sum((a+d)/n * a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) pr,
           sum((a+d)/n * b*c/n + (b+c)/n * a*d/n) FILTER (WHERE a+b > 0 AND c+d > 0) psqr,
           sum((b+c)/n * b*c/n) FILTER (WHERE a+b > 0 AND c+d > 0) qs
    FROM (SELECT *, a+b+c+d AS n FROM t) x
    GROUP BY analysis, grp
)
SELECT analysis, grp, strata_both, exposed_n, exposed_above, unexposed_n, unexposed_above,
       -- 粗 OR（Woolf）：只在第 1 组有意义（每个项目一层，合计行 = 三个项目合在一起不分层）
       CASE WHEN analysis LIKE '1%' THEN round(exposed_above*(unexposed_n-unexposed_above)/((exposed_n-exposed_above)*unexposed_above), 2) END AS or_crude,
       CASE WHEN analysis LIKE '1%' THEN round(exp(ln(exposed_above*(unexposed_n-unexposed_above)/((exposed_n-exposed_above)*unexposed_above))
            - 1.96*sqrt(1/exposed_above + 1/(exposed_n-exposed_above) + 1/unexposed_above + 1/(unexposed_n-unexposed_above))), 2) END AS crude_lo,
       CASE WHEN analysis LIKE '1%' THEN round(exp(ln(exposed_above*(unexposed_n-unexposed_above)/((exposed_n-exposed_above)*unexposed_above))
            + 1.96*sqrt(1/exposed_above + 1/(exposed_n-exposed_above) + 1/unexposed_above + 1/(unexposed_n-unexposed_above))), 2) END AS crude_hi,
       round(r/s, 2) AS or_mh,
       round(exp(ln(r/s) - 1.96*sqrt(pr/(2*r*r) + psqr/(2*r*s) + qs/(2*s*s))), 2) AS lo,
       round(exp(ln(r/s) + 1.96*sqrt(pr/(2*r*r) + psqr/(2*r*s) + qs/(2*s*s))), 2) AS hi
FROM m
ORDER BY analysis, grp = '合计', grp;
```
