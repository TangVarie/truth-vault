"""
check_system_map.py
═══════════════════════════════════════════════════════════════════════════

三件事，都是【止血】性质的，不是功能：只读，不碰库，不联网。

  G1  数据流向图里点名的东西必须还在盘上(docs/00-START-HERE.md §3)
  G2  ci.yml 里的内联 heredoc 块数只许降不许升(棘轮)
  G3  每盏打哨兵行的夜跑灯必须在登记册里(docs/29-lights-registry.md)
  G4  features-sync 的每请求篇数与它注释里那句实测记录必须对得上
  G5  投流/维护三列和 G-26 的 10 列不得映进指标列(金额两列不进 .sql)
  G6  ci.yml 的字节数不得超过上限(体积棘轮)
  G7  每个 scripts/check_*.py 都得有一个 workflow 步骤用 python 跑它(不跑的要登记理由);
      scripts/ci/ 下每个 .py / .sql 都得有一个步骤把它喂给 python - / psql
  G8  三个 Railway 服务的路径过滤(watchPatterns)先全包含、只排除运行时不读的路径;
      仓库根及 worker/、onboarder/ 下不许再有 railway.json / railway.toml

⚠️ **这三条各自挡得住什么、挡不住什么，写在下面每一节里。一个说不清自己边界的
守卫，用的人会高估它。**

2026-09-21 起因(D-075)：owner 说"越来越接近屎山"。量下来不是屎山 —— 边界干净、
注释异常好、没有改一处炸三处的耦合。真正的病是**地图缺失**：
"哪条路写哪张表"没有任何单一权威来源，于是每次动手都得重新考古(那天一个上午
去生产库考古了三次)。这个脚本守的就是那张新画的地图。

用法:
    python check_system_map.py            # 三条都跑
    python check_system_map.py --only g1  # 只跑一条(写反证时用)

退出码: 0 = 全过; 1 = 至少一条不过。
"""
from __future__ import annotations

import argparse
import ast
import itertools
import json
import re
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MAP_DOC = ROOT / "docs" / "00-START-HERE.md"
LIGHTS_DOC = ROOT / "docs" / "29-lights-registry.md"
CI = ROOT / ".github" / "workflows" / "ci.yml"
FEATURES_WF = ROOT / ".github" / "workflows" / "features-sync.yml"

# G2 的棘轮基线。2026-09-21 实测 ci.yml 里 79 个内联 heredoc 块。
# ⚠️ 这个数【只许往下调】。要加新守卫就写成 scripts/ 里的脚本, ci.yml 里只留调用
#    —— 那样不增加 heredoc 块数, 这条闸不会挡你。
# 2026-09-24 (D-085): 78 → 76, 评论解析单测与特征层编排自检两块挪进 scripts/check_*.py。
# 2026-12-22 (ROC-11): 66 → 3, 通道 1 那块随脚本删掉 (D-253), 别的 61 个内联 python 块逐字搬进 scripts/ci/。剩的 3 处都在「每个内联 python 块都有结束符」那一步:
#    它自己这一块, 加正文里两处提到这个写法的地方。
CI_HEREDOC_CAP = 3   # 2026-12-01 给 G6 腾地方 (D-075): TV-01 / D-056 两块逐字挪进 scripts/check_eval_provenance.py、check_core_fields_absent.py: 68 → 66; 2026-11-25 S-09: README Step 0 清单检查挪进 scripts/check_schema_deploy_list.py: 69 → 68; 2026-11-14 audit: SQL text invariants extracted;  2026-10-08 D-090 退饱和灯: 75 → 74; 2026-10-19 看门狗自检挪进 scripts/check_sync_watchdog.py: 74 → 72; 2026-10-29 D-132 发帖对账灯自检全进 --selftest: 72 → 71
HEREDOC = "<<'PY'"


# ══════════════════════════════════════════════════════════════════════
# 盘上真值
# ══════════════════════════════════════════════════════════════════════

def _tv_tables_and_views() -> set[str]:
    """从 schemas/*.sql 里解析出 truth_vault 的表和视图名。

    ⚠️ 用【建表语句】而不是连库: CI 的 python job 没有库, 而且这条守卫要在最便宜
    的环境里就能跑。代价是"迁移写了但没 apply 到生产"它看不出来 —— 那是
    assert_db_schema_ready() 的活, 不是这里的。
    """
    out: set[str] = set()
    pat = re.compile(
        r'create\s+(?:table|(?:or\s+replace\s+)?view)\s+'
        r'(?:if\s+not\s+exists\s+)?(?:truth_vault\.)?"?([a-z_][a-z0-9_]*)"?',
        re.I)
    for f in sorted((ROOT / "schemas").glob("*.sql")):
        out |= set(pat.findall(f.read_text(encoding="utf-8", errors="ignore")))
    return out


def _scripts() -> set[str]:
    return {p.name for p in (ROOT / "scripts").glob("*.py")}


def _workflows() -> set[str]:
    return {p.name for p in (ROOT / ".github" / "workflows").glob("*.yml")}


# ══════════════════════════════════════════════════════════════════════
# G1 · 图里点名的东西必须还在
# ══════════════════════════════════════════════════════════════════════
#
# 挡得住: 表/视图改名或删掉、脚本删掉或改名、workflow 改名 —— 而图没跟着改。
#
# 挡【不】住: 语义漂移。图说"A 喂 B"而代码改成了"A 喂 C", 两个名字都还在盘上,
#   这条一声不吭。它保证的只是【图里没有已经不存在的东西】, 不是【图是对的】。
#
# ⚠️ 为什么只扫带 <!-- map-guard --> 标记的 mermaid 块, 不扫全文:
#   2026-09-21 先写了个扫全文猜标识符的版本, 当场自证会误报 ——
#     · `sync_feishu_notes_to_truth_vault.py` 里的 `truth_vault.py` 被当成表名;
#     · 文档里提到 autowriter 仓的 `core.py` / `app.py`, 本仓盘上当然没有。
#   一个会误报的守卫比没有守卫更糟(它会被人关掉, 然后真问题也没人管了)。
#   所以改成【只认显式前缀】: 图里写 `tv:notes` 才查, 写散文不查。

TOKEN = re.compile(r'\b(tv|script|wf):([A-Za-z_][A-Za-z0-9_.-]*)')


def _guarded_blocks(text: str) -> list[str]:
    """带 <!-- map-guard --> 标记的 mermaid 代码块。"""
    out = []
    for m in re.finditer(r'<!--\s*map-guard\s*-->\s*```mermaid\n(.*?)```',
                         text, re.S):
        out.append(m.group(1))
    return out


def check_map(verbose: bool = True) -> list[str]:
    problems: list[str] = []
    if not MAP_DOC.exists():
        return [f"{MAP_DOC.relative_to(ROOT)} 不在了 —— 数据流向图是这仓唯一的活地图"]

    text = MAP_DOC.read_text(encoding="utf-8")
    blocks = _guarded_blocks(text)
    if not blocks:
        # 图被删了 / 标记被拿掉了 = 守卫变成空转。这本身就是要报的事。
        return [f"{MAP_DOC.relative_to(ROOT)} 里没有带 <!-- map-guard --> 的 mermaid 块 "
                "—— 图没了或者标记被拿掉了, 这条守卫正在空转"]

    tables, scripts, wfs = _tv_tables_and_views(), _scripts(), _workflows()
    seen = 0
    for blk in blocks:
        for kind, name in TOKEN.findall(blk):
            seen += 1
            if kind == "tv" and name not in tables:
                problems.append(
                    f"图里写着 tv:{name}, 但 schemas/*.sql 里没有这张表/视图")
            elif kind == "script" and name not in scripts:
                problems.append(
                    f"图里写着 script:{name}, 但 scripts/ 下没有这个文件")
            elif kind == "wf" and name not in wfs:
                problems.append(
                    f"图里写着 wf:{name}, 但 .github/workflows/ 下没有这个文件")
    if verbose:
        print(f"  G1 图里 {len(blocks)} 个受守块 / 点名 {seen} 处 "
              f"(盘上: {len(tables)} 表视图 · {len(scripts)} 脚本 · {len(wfs)} workflow)")
    return problems


# ══════════════════════════════════════════════════════════════════════
# G2 · ci.yml 的内联 heredoc 棘轮
# ══════════════════════════════════════════════════════════════════════
#
# 为什么钉【块数】而不是行数: 病灶是"守卫逻辑内联在 YAML 里", 不是"文件长"。
#   钉行数会把正常的改注释、加一行调用都挡掉 —— 那种闸会被人拆掉(D-053)。
#   钉块数则精确对应那条规矩: 新守卫写成 scripts/ 里的脚本, ci.yml 只留调用。
#   照规矩做, 块数不变, 这条闸根本不会挡你。
#
# 为什么值得钉: ci.yml 7,713 行 / 79 个内联块, GitHub 【整份解析】。
#   本仓已经发生过一次: 一个 ${{ }} 占位符写错 → 整份被拒 → 0 个 job / 0 秒,
#   而本地 yaml.safe_load 看不出来。守卫机器自己是最大的那个单点。
#
# 挡【不】住: 别的 workflow 里新增内联块, 以及把一个 200 行的块塞成 400 行。
#   它只管 ci.yml 的块数不再增长。

def check_ci_ratchet(verbose: bool = True) -> list[str]:
    if not CI.exists():
        return [".github/workflows/ci.yml 不在了"]
    n = CI.read_text(encoding="utf-8").count(HEREDOC)
    if verbose:
        print(f"  G2 ci.yml 内联 heredoc {n} 块 (棘轮上限 {CI_HEREDOC_CAP})")
    if n > CI_HEREDOC_CAP:
        return [
            f"ci.yml 的内联 heredoc 从 {CI_HEREDOC_CAP} 涨到了 {n} 块。"
            "新守卫请写成 scripts/check_*.py, ci.yml 里只留一行调用 —— "
            "那样块数不变, 这条闸不会挡你。"
            "真要内联(比如它就是在测 YAML 本身), 把本文件的 CI_HEREDOC_CAP 调上去, "
            "并在 DECISIONS.md 里说清为什么这一块必须内联。"]
    if n < CI_HEREDOC_CAP:
        # 有人把内联块抽出去了 —— 好事, 但棘轮要跟着收紧, 否则白抽。
        return [
            f"ci.yml 的内联 heredoc 降到了 {n} 块(棘轮还停在 {CI_HEREDOC_CAP})。"
            f"把本文件的 CI_HEREDOC_CAP 改成 {n}, 把这次的成果锁住 —— "
            "不锁的话下一个人能不声不响地加回来。"]
    return []


# ══════════════════════════════════════════════════════════════════════
# G3 · 每盏灯必须在登记册里
# ══════════════════════════════════════════════════════════════════════
#
# 规矩(docs/29): 加灯之前先回答"谁看、多久看、红了谁负责"。答不上来就别加。
# 这条把那个规矩变成可执行的: 打了哨兵行 = 是一盏夜跑灯 = 必须在册。
#
# 挡【不】住: 登记册里那三个答案是不是【真的】。写"owner 每周看一次"而没人真看,
#   这条照样绿。它挡的是"悄悄加一盏没人认领的灯", 不是"认领了但没履行"。

SENTINEL = re.compile(r'\b([A-Z][A-Z0-9_]*_CHECK_DONE)\s+rc=')


def check_lights(verbose: bool = True) -> list[str]:
    if not LIGHTS_DOC.exists():
        return [f"{LIGHTS_DOC.relative_to(ROOT)} 不在了 —— 灯登记册是 D-075 那条规矩的载体"]
    registry = LIGHTS_DOC.read_text(encoding="utf-8")
    if "<!-- lights-registry -->" not in registry:
        return [f"{LIGHTS_DOC.relative_to(ROOT)} 里没有 <!-- lights-registry --> 标记 "
                "—— 登记表被删了或者改了形状, 这条守卫正在空转"]

    problems: list[str] = []
    found = 0
    for f in sorted((ROOT / "scripts").glob("*.py")):
        if f.name == Path(__file__).name:
            continue
        for name in sorted(set(SENTINEL.findall(f.read_text(encoding="utf-8", errors="ignore")))):
            found += 1
            if name not in registry:
                problems.append(
                    f"{f.name} 打了哨兵行 {name}(= 一盏夜跑灯), 但它不在 "
                    f"docs/29-lights-registry.md 里。"
                    "先回答『谁看 · 多久看一次 · 红了谁负责』, 答案写进登记表; "
                    "答不上来就别加这盏灯。")
            elif f.name not in registry:
                problems.append(
                    f"{name} 在登记册里, 但脚本名 {f.name} 不在 —— "
                    "多半是脚本改名了而登记册没跟上。")
    if verbose:
        print(f"  G3 扫到 {found} 盏打哨兵行的灯")
    return problems


# ══════════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════
# G4 · features-sync 的批大小必须和它注释里那句实测记录一致
# ══════════════════════════════════════════════════════════════════════
#
# 2026-09-21 run #2 的教训: 那一步的注释写着"6 篇 ≈ 36-48 次调用 < Railway 边缘
# 5min"。这句话曾经是对的, 后来语料变长、每批涨到 4m43s-5m02s, 第四批撞破 5 分钟
# 回 502; 而 502 只切断边缘连接, worker 还在后台握着 ingest 锁 —— 后面 8 个项目
# 全部 409。那一轮跑了 20 分钟只成 24 篇, job 却报 success(409/502 都算 transient)。
#
# 也就是说: **一句过期的安全假设, 让这一步假绿了整整一轮**。D-073 那次 timeout
# 裸奔几个月, 起因是同一种东西 —— 注释里的数字和代码里的数字漂开了。
#
# 这条钉的就是那个漂开: 注释里的"N 篇 ≈ ..."必须等于 FEAT_REQ_MAX=N。
#
# 挡【不】住: 注释里那句话本身对不对。3 篇哪天也变慢到破 5 分钟, 这条照样绿 ——
#   它保证的是"代码和注释说的是同一个数", 不是"这个数是安全的"。真安全边界只有
#   实测能给, 所以注释里要求写的是【实测记录】而不是估算。

REQ_MAX = re.compile(r'^\s*FEAT_REQ_MAX=(\d+)', re.M)
REQ_DOC = re.compile(r'【每请求篇数 = (\d+)】')


def check_features_batch(verbose: bool = True) -> list[str]:
    if not FEATURES_WF.exists():
        return ["features-sync.yml 不在了"]
    t = FEATURES_WF.read_text(encoding="utf-8")
    code = REQ_MAX.findall(t)
    doc = REQ_DOC.findall(t)
    if len(code) != 1:
        return [f"features-sync.yml 里 FEAT_REQ_MAX 出现 {len(code)} 次(应为 1) "
                "—— 这条守卫认不出该钉哪个"]
    if len(doc) != 1:
        return ["features-sync.yml 的注释里找不到「【每请求篇数 = N】」那句实测记录 "
                "(或出现了多次)。那句话是这条守卫的另一半, 删了它这条就空转了 —— "
                "而上一次假绿的起因正是注释与代码漂开。"]
    if verbose:
        print(f"  G4 features-sync 每请求 {code[0]} 篇 (注释记的 {doc[0]} 篇)")
    if code[0] != doc[0]:
        return [f"features-sync.yml: FEAT_REQ_MAX={code[0]}, 但注释里那句实测记录写的是 "
                f"{doc[0]} 篇。改了批大小就要把实测记录一起改 —— "
                "一句过期的安全假设让这一步假绿过整整一轮(2026-09-21 run #2)。"]
    return []


# ══════════════════════════════════════════════════════════════════════

# ── G5: 投流/维护三列永不映指标列 (A13, 2026-09-22)────────────────────────────
# 运营 2026-09-22 确认:「维护效果」填的是【投流前后的曝光量差额】, 投流之后「曝光量」
# 那一列也会被改成投流后的新数字。两件事合起来, 最容易犯的错是把「维护效果」或
# 「维护时间」映到 impressions / reads / interactions / comments_count ——
# 一旦映了, 投流的人工干预量会直接变成这条帖的自然指标, 而且【从数据上看不出来】
# (两个数字长得一模一样)。
# 今天没有任何一份 mapping 这么映, 这条是【前向】守卫: 新表按 _template 抄过去的时候
# 很容易顺手把三列升成 typed。
# 2026-12-08 G-26 (D-201 第 6 条、D-202 第 2 条; 2026-12-10 精简) 加的 10 列 (投流 8 列 + 封面文案 + 撰稿人) 同走这一条:
#   (a) _template 把 10 列全声明进 project_specific_fields_to_raw_extra; 项目 mapping 要么 10 列全声明, 要么一列都不声明
#       (项目 mapping 这一步先不声明: preflight 第 3 步会把声明了但整列空的列列成提醒, 见 OPEN-ITEMS G-26)。
#   (b) 10 列哪份 mapping 都不许当 field_mapping 的键 —— 映到哪里都不行, 不只是指标列。「开投时评论」像评论数, 不是。
#   (c) 三列 + 10 列都不许经 computed_fields 的 sum 进指标列 (以前只看 field_mapping, 这里补上),
#       也不许当 metrics_from_kv_text 的 sources (键值文本解析出来直接写指标列, 是第三条路)。
#   (d) 金额两列 (投流预算、投流消耗) 不许出现在仓库里任何 .sql 的正文里 (去掉 -- 和 /* */ 注释后): 不进视图。
# 反证每次都跑 (_g5_selftest): 上面每种改坏各造一份合成的 mapping / SQL, 都得红; 一份好的得绿。
# ⚠️ 挡不住什么(D-051):
#   · 挡不住运营在飞书那一端把投流后的数字填回「曝光量」—— 那是 audit_log 逐夜读数去对账的事
#     (D-078 / D-133: 投流日期写在「维护情况」的 9/15🍟 值里, 前后读数见 truth_vault.v_paid_boost_readings;
#     metric_snapshots 每个窗口只留最后一次, 当不了基线)。
#   · 挡不住把三列映到【别的】typed 列(比如 raw 文本列), 只钉住这几个指标列 (10 列不在此列, 见 (b))。
#   · 只认这 13 个列名: 运营改了名再映进指标列, 它认不出。
#   · (d) 只认 .sql 里的列名字面: Python 里拼的 SQL、按位置 / 动态键取 raw_extra 的写法它看不见; 金额的【值】进仓库是泄漏扫描的事。
_PROMO_COLS = ("维护情况", "维护时间", "维护效果")
_G26_COLS = ("投流预算", "投流人群", "投流平台", "开投时间", "开投时评论", "投流消耗",
             "投流结果", "投流备注", "封面文案", "撰稿人")
_G26_AMOUNT_COLS = ("投流预算", "投流消耗")
_G5_TEMPLATE = "_template.yaml"
_METRIC_COLS = ("impressions", "reads", "interactions", "comments_count",
                "likes", "saves", "shares")
_SQL_COMMENT = re.compile(r"/\*.*?\*/|--[^\n]*", re.S)


def _g5_problems(mappings: dict[str, dict], sql_texts: dict[str, str]) -> tuple[list[str], dict[str, int]]:
    """{文件名: mapping}、{文件名: SQL 原文} → (问题, 计数)。纯函数, 反证直接喂合成的。"""
    problems: list[str] = []
    n = {"promo": 0, "g26_all": 0, "g26_none": 0}
    for name, m in sorted(mappings.items()):
        fm = m.get("field_mapping") or {}
        allow = set(m.get("project_specific_fields_to_raw_extra") or [])
        for col in _PROMO_COLS:
            if col in allow:
                n["promo"] += 1
            tgt = fm.get(col)
            if tgt in _METRIC_COLS:
                problems.append(
                    f"{name}: field_mapping 把「{col}」映到了 {tgt} —— "
                    f"这一列装的是投流的人工干预量, 映进指标列之后就再也分不出来了。"
                    f"它只能进 project_specific_fields_to_raw_extra。")
        for col in _G26_COLS:                                                    # (b)
            if col in fm:
                problems.append(
                    f"{name}: field_mapping 映了 G-26 的「{col}」(→ {fm[col]})。这 {len(_G26_COLS)} 列只进 raw_extra 顶层, "
                    f"不升 typed 列、不当中间量" + ("; 进指标列之后投流的人工量就和自然指标分不开了" if fm[col] in _METRIC_COLS
                                                    else "") + "。")
        for tgt, spec in (m.get("computed_fields") or {}).items():               # (c)
            srcs = spec.get("sum") if isinstance(spec, dict) else None
            if tgt in _METRIC_COLS and isinstance(srcs, list):
                for col in (*_PROMO_COLS, *_G26_COLS):
                    if col in srcs:
                        problems.append(f"{name}: computed_fields.{tgt} 的 sum 里有「{col}」—— 投流相关的列不许加进指标列。")
        kv_srcs = (m.get("metrics_from_kv_text") or {}).get("sources") or []         # (c) 第三条路
        for col in (*_PROMO_COLS, *_G26_COLS):
            if col in kv_srcs:
                problems.append(f"{name}: metrics_from_kv_text.sources 里有「{col}」—— 解析出来的数会直接写进指标列, "
                                "投流相关的列不许当它的源。")
        have = [c for c in _G26_COLS if c in allow]                              # (a)
        missing = [c for c in _G26_COLS if c not in allow]
        if not missing:
            n["g26_all"] += 1
        elif not have:
            n["g26_none"] += 1
        if name == _G5_TEMPLATE and missing:
            problems.append(f"{name}: G-26 的 {len(_G26_COLS)} 列没全声明进 project_specific_fields_to_raw_extra, 缺 {len(missing)} 列: "
                            f"{'、'.join(missing)}。新表照模板抄, 模板不声明, 运营一填就落 _undeclared、每晚点名。")
        elif have and missing:
            problems.append(f"{name}: G-26 的 {len(_G26_COLS)} 列只声明了 {len(have)} 列, 缺 {'、'.join(missing)}。要么 {len(_G26_COLS)} 列一起声明 "
                            "(照 _template 那一段), 要么一列都不声明。")
    for name, text in sorted(sql_texts.items()):                                 # (d)
        hit = [c for c in _G26_AMOUNT_COLS if c in _SQL_COMMENT.sub("", text)]
        if hit:
            problems.append(f"{name}: SQL 正文里出现了金额列 {'、'.join(hit)}。金额只留在库里的 raw_extra, "
                            "不进任何视图 (G-26, owner 12-07)。")
    return problems, n


_G5_GOOD_TPL = {"field_mapping": {"曝光量": "impressions", "实时数据.评论数": "comments_count"},
                "project_specific_fields_to_raw_extra": [*_PROMO_COLS, "评论区明细", *_G26_COLS],
                "computed_fields": {"interactions": {"sum": ["点赞数", "评论数"]}}}
_G5_GOOD = {_G5_TEMPLATE: _G5_GOOD_TPL,
            "none.yaml": {"field_mapping": {"曝光量": "impressions"}, "project_specific_fields_to_raw_extra": ["维护情况"]},
            "all.yaml": {"field_mapping": {"曝光量": "impressions"}, "project_specific_fields_to_raw_extra": list(_G26_COLS)}}
_G5_GOOD_SQL = {"ok.sql": "create or replace view v as select raw_extra->>'开投时间' as t, raw_extra->>'开投时评论' as c\n"
                          "from truth_vault.notes; -- 投流预算 不进视图\n/* 投流消耗 也不进 */"}
_G5_BAD = [   # (改坏的 mappings, 改坏的 SQL); mappings 盖在 _G5_GOOD 上
    ({_G5_TEMPLATE: {}}, {}),                                                                       # (a) 模板整段没了
    ({_G5_TEMPLATE: dict(_G5_GOOD_TPL, project_specific_fields_to_raw_extra=list(_G26_COLS[:-1]))}, {}),  # (a) 模板缺一列
    ({"part.yaml": {"field_mapping": {}, "project_specific_fields_to_raw_extra": ["投流预算", "开投时间"]}}, {}),  # (a) 只声明一半
    ({"m.yaml": {"field_mapping": {"开投时评论": "comments_count"}}}, {}),                           # (b) 进指标列
    ({"m.yaml": {"field_mapping": {"封面文案": "title"}}}, {}),                                      # (b) 进别的 typed 列
    ({"m.yaml": {"field_mapping": {"撰稿人": "_writer_raw"}}}, {}),                                  # (b) 当中间量
    ({"m.yaml": {"field_mapping": {}, "computed_fields": {"comments_count": {"sum": ["开投时评论"]}}}}, {}),  # (c)
    ({"m.yaml": {"field_mapping": {}, "computed_fields": {"impressions": {"sum": ["曝光量", "维护效果"]}}}}, {}),  # (c) 三列
    ({"m.yaml": {"field_mapping": {}, "metrics_from_kv_text": {"sources": ["投流备注"],
                                                               "extract": {"comments_count": ["评论"]}}}}, {}),  # (c) kv 文本
    ({"m.yaml": {"field_mapping": {"维护效果": "impressions"}}}, {}),                                # 原 G5
    ({}, {"v.sql": "create or replace view v as select raw_extra->>'投流消耗' as spend from truth_vault.notes;"}),  # (d)
    ({}, {"v.sql": "select (raw_extra->'投流预算')::numeric from truth_vault.notes -- 预算\n"}),       # (d) 注释前有正文
]


def _g5_selftest() -> list[str]:
    bad = [f"G5 反证没红: 第 {i} 条改坏的 mapping / SQL 应该判红, 却过了"
           for i, (ms, sql) in enumerate(_G5_BAD, 1) if not _g5_problems({**_G5_GOOD, **ms}, sql)[0]]
    good, _ = _g5_problems(_G5_GOOD, _G5_GOOD_SQL)
    if good:
        bad.append(f"G5 反证: 好的合成 mapping / SQL 应该过, 却判红了: {good[0]}")
    return bad


def check_promo_not_metric(verbose: bool = True) -> list[str]:
    mappings = {f.name: yaml.safe_load(f.read_text(encoding="utf-8")) or {}
                for f in sorted(ROOT.glob("mappings/*.yaml"))}
    sql = {str(p.relative_to(ROOT)): p.read_text(encoding="utf-8", errors="ignore")
           for p in sorted(ROOT.rglob("*.sql")) if ".git" not in p.parts}
    problems, n = _g5_problems(mappings, sql)
    bad = _g5_selftest()
    if verbose:
        print(f"  G5 投流列零指标映射 (三列共在 {n['promo']} 处声明进 raw_extra; G-26 的 {len(_G26_COLS)} 列 "
              f"{n['g26_all']} 份全声明、{n['g26_none']} 份暂不声明, 共 {len(mappings)} 份; 金额两列不在 {len(sql)} 份 .sql 里); "
              f"反证 {len(_G5_BAD) + 1} 条" + ("都按预期" if not bad else f"有 {len(bad)} 条不对"))
    return problems + bad


# ══════════════════════════════════════════════════════════════════════
# G6 · ci.yml 的【体积】棘轮
# ══════════════════════════════════════════════════════════════════════
#
# 2026-09-22 撞出来的硬闸, 不是风格问题:
#   511,110 字节 → CI 正常跑
#   516,314 字节 → GitHub **startup_failure**: 0 个 job、瞬间红、日志里什么都没有,
#                  运行列表里连 workflow 名都显示不出来(退成文件路径 .github/workflows/ci.yml)。
# 也就是说超限之后【整个 CI 不跑】, 而表面看只是"红了一下"。这是最难查的一类红。
# G2 数的是 heredoc 块【数】, 挡不住"块数不变但每块越写越长"—— 这次就是这么超的
# (只加了一个步骤里的 14 条断言 + 注释)。所以要再加一把尺子量字节。
#
# 挡【不】住:
#   · 挡不住别的 workflow 文件超限(只量 ci.yml)。
#   · 上限是【经验值】不是 GitHub 文档值 —— 我只知道 511,110 能跑、516,314 不能。
#     所以卡在 505,000: 比已知能跑的还低 6KB, 留一点余量, 且逼着新守卫往 scripts/ 走。
#   · 挡不住"把内容挪进 scripts/ 但那个脚本本身是空跑"。那是各自反证的事。
CI_BYTES_CAP = 505_000


def check_ci_size(verbose: bool = True) -> list[str]:
    if not CI.exists():
        return [".github/workflows/ci.yml 不在了"]
    n = len(CI.read_bytes())
    if verbose:
        print(f"  G6 ci.yml {n:,} 字节 (上限 {CI_BYTES_CAP:,}; 实测 516,314 会 startup_failure)")
    if n > CI_BYTES_CAP:
        return [
            f"ci.yml 涨到 {n:,} 字节, 超过 {CI_BYTES_CAP:,}。"
            "实测 516,314 字节时 GitHub 直接 startup_failure —— 0 个 job, 整个 CI 不跑, "
            "而且日志里看不出原因。把新加的内联块抽成 scripts/ 里的脚本, "
            "ci.yml 只留一行调用(D-075)。"]
    return []


# ══════════════════════════════════════════════════════════════════════
# G7 · 每个 scripts/check_*.py 都得真有一步在跑它
# ══════════════════════════════════════════════════════════════════════
#
# G6 逼着守卫从 ci.yml 往 scripts/ 搬(2026-12-01 又整块搬了 TV-01 / D-056 两块)。搬完以后最安静的
# 坏法是「文件还在、调用那一行没了」: 守卫从 CI 里消失, CI 照样绿, G2 / G6 反而因为块少了、字节少了更好过。
# 这条钉的是: 每个 scripts/check_*.py 至少被某个 .github/workflows/*.yml 的某一步【用 python 当脚本跑】。
# 只进 py_compile 清单那种「只编译」不算。不在 CI 跑的写进 NOT_RUN 并写明理由;
# NOT_RUN 里的文件没了, 或者其实已经有步骤在跑, 也红(登记过期)。
# 理由是「由另一个 check 脚本用子进程跑」的, 再登记进 RUN_BY: 那个脚本自己得有步骤在跑, 源码里还得真有
#   一个 subprocess.…(…) 调用、参数里写着这个文件名 —— 那几行被删了也红, 不会悄悄少跑一个守卫。
#
# 怎么算「跑」(_g7_scripts_run): 把 run: 按 bash 的规矩切词(_g7_words: 单双引号、反斜杠转义、词首的 # 注释;
#   只有没加引号、没转义的 ( ) ; < > | & 才是操作符), 接上续行和跨行引号, 跳过 heredoc 正文
#   (那是喂给解释器的 stdin, 不是 shell 命令), 再按操作符切成一条条命令。
#   命令词是 python / python3 / 任何 …/python(比如 "$RUNNER_TEMP/cm/bin/python"), 前面可以有
#   VAR=… / if / ! / time / exec / env; 跳过开关后第一个参数是 check_x.py、scripts/check_x.py、
#   ./check_x.py 或 ../scripts/check_x.py。开关只跳白名单里【不会让 python 提前退出、也不改跑什么】的:
#   -u -B -E -I -O -P -s -S -q -v -b -d -i -R(可连写, 如 -uB)和 -W x / -X x(参数可连写, 如 -Xutf8);
#   别的开关(-V -h --version -c -m -x …)一律当没跑。
#   算: python check_x.py / python3 check_x.py --selftest / python scripts/check_x.py /
#       "$RUNNER_TEMP/…/python" check_x.py / cd scripts && python check_x.py
#   不算: echo python check_x.py / echo ';' python check_x.py / true  # ; python check_x.py /
#         test -f scripts/check_x.py / python -V check_x.py / python -m py_compile scripts/check_x.py /
#         python - <<'PY' 正文里出现的 python check_x.py
# scripts/ci/ (2026-12-22, ROC-11: 从 ci.yml 逐字搬出来的内联块) 同一条规矩, 认的是喂给 stdin 的写法:
#   算: python - < ci/x.py / python - < scripts/ci/x.py / psql -v ON_ERROR_STOP=1 < scripts/ci/x.sql
#   不算: python ci/x.py(sys.path[0] 会变成 scripts/ci, 里面 import _common 之类就断了, 不是搬之前的跑法) /
#         cat … / 命令和扩展名对不上 / psql 带了 -c 或 -f(那样它不读 stdin)
# 反证每次都跑(_g7_selftest, CI 只调一行): 上面每种写法按预期算 / 不算; 把真 workflow 里某个只被一行
#   调用跑的 check_*.py 改成 echo skipped、或者只留在注释里 → 红; NOT_RUN 里登记一个不存在的文件 → 红;
#   一个已经在跑的写进 NOT_RUN → 红; RUN_BY 的带跑脚本不跑了、或者源码里只剩注释 / print 里的文件名 → 红;
#   把跑某个 scripts/ci/ 文件的那一行改成 echo skipped → 红。
#
# 挡【不】住(下面这些会【误绿】):
#   · 死代码。它只认「这条命令是 python 跑 check_x.py」, 不推 shell 的控制流: false && python check_x.py、
#     exit 0; python check_x.py、if false; then python check_x.py; fi、定义了却没人调的 shell 函数
#     f() { python check_x.py; } —— 这些都算跑了。2026-12-01 的 17 个 workflow 里没有这种写法, review 时看一眼。
#   · 它不是 bash: $(…) / $((…)) 收尾的 ) 后面紧跟的词会被当成命令词(echo $(date) python check_x.py 算跑了)。
#   · 被调用了但那一步 if: false / continue-on-error, 或者整个 workflow 根本不触发 —— 它只看「有没有一步在跑」。
#   · 脚本本身空跑。那是各自反证的事。RUN_BY 只看「有这么一个子进程调用」, 不看它是不是在死代码里。
# 不会静默的(会红, 用不着它挡): 跑在错的 working-directory —— can't open file。
# 认不出来的(会【误红】): 用变量($PY check_x.py)、python -m、bash -c "…"、`…`、"$(python check_x.py)"
#   之类间接跑的。遇到了就改 _g7_scripts_run 的认法(加一条反证), 或者写进 NOT_RUN 并写明理由。
NOT_RUN = {
    "check_flywheel_health.py": "手动跑的只读体检(连生产库, docs/12、scripts/README.md), 不是 CI 守卫",
    "check_relay_failover.py": "由 check_prompt_cache_fallback.py §8 用子进程跑(ci.yml 只调后者)",
}
RUN_BY = {"check_relay_failover.py": "check_prompt_cache_fallback.py"}   # 被带着跑的 → 带它跑的那个
_G7_PY = re.compile(r"python(?:3(?:\.\d+)?)?")
_G7_ARG = re.compile(r"(?:\./|\./scripts/|\.\./scripts/|scripts/)?(check_[^/\s]+\.py)")
_G7_FLAG = re.compile(r"-[bBdEiIOPqRsSuv]+")
_G7_FLAG_ARG = re.compile(r"-[bBdEiIOPqRsSuv]*[WX](.*)")      # 组 1 空 = 参数是下一个词
_G7_STDIN = re.compile(r"(?:\./|\./scripts/|\.\./scripts/|scripts/)?(ci/[^/\s]+\.(py|sql))")   # 喂给 stdin 的 scripts/ci/ 文件
_G7_PREFIX = {"if", "then", "elif", "else", "do", "while", "until", "!", "{", "time", "exec", "env"}
_G7_OPS = "();<>|&"


def _g7_words(text: str) -> list[tuple[str, bool]]:
    """按 bash 的规矩切词 → [(词, 是不是操作符)]。只有没加引号、没转义的 ( ) ; < > | & 才是操作符
    (echo ';' 里那个分号只是 echo 的参数); # 只在词首才开注释(a#b 是一个词)。引号没闭合 → ValueError。"""
    out: list[tuple[str, bool]] = []
    word: list[str] | None = None                                # None = 当前不在词里
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n" or c in _G7_OPS:
            if word is not None:
                out.append(("".join(word), False))
                word = None
            j = i + 1
            if c in _G7_OPS:
                while j < n and text[j] in _G7_OPS:
                    j += 1
                out.append((text[i:j], True))
            i = j
        elif c == "#" and word is None:                          # 注释: 到行尾
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif c == "\\" and text[i + 1:i + 2] == "\n":            # 续行
            i += 2
        else:
            if word is None:
                word = []
            if c in "'\"":
                j = i + 1
                while j < n and text[j] != c:
                    j += 2 if c == '"' and text[j] == "\\" else 1
                if j >= n:
                    raise ValueError("引号没闭合")
                word.append(text[i + 1:j])
                i = j + 1
            elif c == "\\":                                      # 转义: 下一个字符原样进词
                word.append(text[i + 1:i + 2])
                i += 2
            else:
                word.append(c)
                i += 1
    if word is not None:
        out.append(("".join(word), False))
    return out


def _g7_scripts_run(run: str) -> set[str]:
    """一段 run: 里被 python 当脚本跑的 check_*.py, 加上喂给 python - / psql 的 ci/*.py、ci/*.sql(带 ci/ 前缀)。
    认不出来的写法一律算没跑(误红);
    但它不推 shell 的控制流, 死代码里的调用照样算跑了(误绿), 见 G7 头注释「挡【不】住」。"""
    lines, out, i = run.split("\n"), set(), 0
    while i < len(lines):
        chunk = lines[i]
        i += 1
        while True:
            if chunk.rstrip().endswith("\\") and i < len(lines):      # 续行
                chunk = chunk.rstrip()[:-1] + " " + lines[i]
                i += 1
                continue
            try:
                words = _g7_words(chunk)
                break
            except ValueError:                                         # 引号跨行: 接上下一行再切
                if i >= len(lines):
                    words = []
                    break
                chunk += "\n" + lines[i]
                i += 1
        at_cmd, k, tags, reads = True, 0, [], ""                        # reads: 当前这条命令从 stdin 吃哪种文件
        while k < len(words):
            w, is_op = words[k]
            k += 1
            if is_op:
                if "<" in w or ">" in w:                               # 重定向: 连同后面那个词一起跳过
                    if w == "<<" and k < len(words):
                        tags.append(words[k][0].lstrip("-"))
                    fed = _G7_STDIN.fullmatch(words[k][0]) if w == "<" and k < len(words) else None
                    if fed and fed.group(2) == reads:
                        out.add(fed.group(1))
                    k += 1
                else:
                    at_cmd, reads = True, ""
                continue
            if not at_cmd:
                continue
            if w in _G7_PREFIX or re.match(r"[A-Za-z_][A-Za-z0-9_]*=", w):
                continue
            at_cmd = False
            if w == "psql":
                args = [a for a, _ in itertools.takewhile(lambda x: not x[1], words[k:])]
                reads = "" if any(re.match(r"-[A-Za-z]*[cf]|--(command|file)\b", a) for a in args) else "sql"
            if not _G7_PY.fullmatch(w.rsplit("/", 1)[-1]):
                continue
            j = k
            while j < len(words) and not words[j][1]:
                fa = _G7_FLAG_ARG.fullmatch(words[j][0])
                if _G7_FLAG.fullmatch(words[j][0]):
                    j += 1
                elif fa:
                    j += 1 if fa.group(1) else 2
                else:
                    break
            reads = "py" if j < len(words) and words[j] == ("-", False) else ""
            m = _G7_ARG.fullmatch(words[j][0]) if j < len(words) and not words[j][1] else None
            if m:
                out.add(m.group(1))
        for tag in tags:                                               # heredoc 正文不是 shell
            while i < len(lines) and lines[i].strip() != tag:
                i += 1
            i += 1
    return out


def _g7_subprocess_names(src: str) -> set[str]:
    """源码里每个 subprocess.…(…) 调用的参数里出现过的字符串常量(路径怎么拼都行, 注释 / print 里的不算)。"""
    names: set[str] = set()
    for node in ast.walk(ast.parse(src)):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess"):
            names |= {c.value for c in ast.walk(node) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
    return names


def _g7_problems(per_run: list[set[str]], have: set[str], not_run: dict[str, str]) -> list[str]:
    called = set().union(*per_run)
    how = {True: "把它喂给 python - / psql(写法见 scripts/ci/README.md)", False: "用 python 跑它(只进 py_compile 清单不算)"}
    problems = [f"scripts/{n} 没有任何 workflow 步骤{how[n.startswith('ci/')]}。"
                "要么接进 ci.yml(一行调用), 要么写进 check_system_map.py 的 NOT_RUN 并写明理由。"
                for n in sorted(have - called - set(not_run))]
    problems += [f"NOT_RUN 里的 {n} 已经不在 scripts/ 了, 把它从 NOT_RUN 删掉。"
                 for n in sorted(set(not_run) - have)]
    problems += [f"NOT_RUN 里的 {n} 其实已经有步骤在跑, 把它从 NOT_RUN 删掉(登记过期)。"
                 for n in sorted(set(not_run) & have & called)]
    return problems


def _g7_run_by_problems(called: set[str], have: set[str], run_by: dict[str, str], src_of) -> list[str]:
    problems = []
    for n, runner in sorted(run_by.items()):
        if n not in have:
            continue                                                   # 文件没了: NOT_RUN 那条会报
        if runner not in have or runner not in called:
            problems.append(f"RUN_BY 说 {n} 由 {runner} 带着跑, 可是 {runner} 自己没有 workflow 步骤在跑。"
                            f"给 {n} 自己接一步 CI, 或者改 RUN_BY / NOT_RUN。")
        elif n not in _g7_subprocess_names(src_of(runner)):
            problems.append(f"RUN_BY 说 {n} 由 {runner} 用子进程跑, 可是 {runner} 里找不到参数写着 {n} 的 "
                            f"subprocess.…(…) 调用。把调用加回去, 或者给 {n} 自己接一步 CI。")
    return problems


_G7_COUNTS = [
    "python check_x.py",
    "python3 check_x.py --selftest",
    "python scripts/check_x.py",
    '"$RUNNER_TEMP/cm/bin/python" check_x.py   # 只装进这个 venv',
    "cd scripts && python check_x.py",
    "set -e\npython -u check_x.py | tee out.txt",
    "python - <<'PY'\nprint(1)\nPY\npython check_x.py",
    "OUT=$(python -X utf8 check_x.py 2>&1) || exit 1",
    "python -uB -Wdefault check_x.py",
    "echo ${#X} a#b; python check_x.py",
]
_G7_IGNORES = [
    "echo skipped",
    "true  # python check_x.py",
    "true  # ; python check_x.py",
    "# a && python check_x.py",
    "# python check_x.py",
    "echo python check_x.py",
    "echo ';' python check_x.py",
    r"echo \; python check_x.py",
    'echo "run: python check_x.py"',
    "test -f scripts/check_x.py",
    "cat scripts/check_x.py",
    "python -V check_x.py",
    "python -h check_x.py",
    "python --version check_x.py",
    "python -m py_compile \\\n  scripts/check_x.py",
    "python - <<'PY'\npython check_x.py\nPY",
    'echo "a\npython check_x.py\n"',
    "python worker/check_x.py",
]
_G7_STDIN_COUNTS = [
    ("python - < ci/x.py", "ci/x.py"),
    ("python - < scripts/ci/x.py", "ci/x.py"),
    ("pip install -q fastapi 'starlette' >/dev/null\npython - < scripts/ci/x.py", "ci/x.py"),
    ("psql -v ON_ERROR_STOP=1 < scripts/ci/x.sql", "ci/x.sql"),
    ('psql -v ON_ERROR_STOP=1 -v cases="$(cat a.json)" < scripts/ci/x.sql', "ci/x.sql"),
]
_G7_STDIN_IGNORES = [
    "echo skipped",
    "true  # python - < ci/x.py",
    "echo python - < ci/x.py",
    "cat < ci/x.py",
    "python ci/x.py",
    "python -m py_compile - < ci/x.py",
    "python check_x.py < ci/x.py",
    "python - > ci/x.py",
    "python -; cat < ci/x.py",
    "python - < ci/x.sql",
    "psql -v ON_ERROR_STOP=1 < scripts/ci/x.py",
    'psql -c "SELECT 1" < scripts/ci/x.sql',
    "psql -f a.sql < scripts/ci/x.sql",
    "psql -qf a.sql < scripts/ci/x.sql",
    "python - <<'PY'\npython - < ci/x.py\nPY",
]
_G7_SUBPROC_YES = 'import subprocess, sys\nsubprocess.run([sys.executable, str(HERE / "check_x.py")], cwd=str(HERE))\n'
_G7_SUBPROC_NO = ['import subprocess\n# subprocess.run(["check_x.py"])\nprint("check_x.py")\n',
                  'import subprocess\nsubprocess.run(["true"])\nNEXT = "check_x.py"\n']


def _g7_selftest(runs: list[str], per_run: list[set[str]], have: set[str]) -> list[str]:
    bad = [f"G7 反证: 这种写法应该算跑了 check_x.py, 却没认出来: {s!r}"
           for s in _G7_COUNTS if _g7_scripts_run(s) != {"check_x.py"}]
    bad += [f"G7 反证: 这种写法不该算跑了 check_x.py, 却算了: {s!r}"
            for s in _G7_IGNORES if "check_x.py" in _g7_scripts_run(s)]
    bad += [f"G7 反证: 这种写法应该算跑了 {want}, 却没认出来: {s!r}"
            for s, want in _G7_STDIN_COUNTS if _g7_scripts_run(s) != {want}]
    bad += [f"G7 反证: 这种写法不该算跑了 scripts/ci/ 的文件, 却算了: {s!r}"
            for s in _G7_STDIN_IGNORES if any(n.startswith("ci/") for n in _g7_scripts_run(s))]
    # 在真 workflow 上动手: 挑一个只被一行调用跑、只跑这一处的 check_*.py
    called_by: dict[str, list[int]] = {}
    for idx, names in enumerate(per_run):
        for n in names:
            called_by.setdefault(n, []).append(idx)
    victim = next(((idx, n) for idx, (r, names) in enumerate(zip(runs, per_run))
                   if "\n" not in r.strip() and len(names) == 1
                   for n in names if called_by[n] == [idx] and n in have and n not in NOT_RUN), None)
    if victim is None:
        return bad + ["G7 反证插不进去: 找不到一个只被一行调用跑的 scripts/check_*.py"]
    idx, n = victim
    fed = next(((i, c) for i, names in enumerate(per_run) for c in sorted(names)
                if c.startswith("ci/") and c in have and called_by[c] == [i]), None)
    if fed is None:
        bad.append("G7 反证插不进去: 没有一步在跑 scripts/ci/ 下的文件")
    elif not any(f"scripts/{fed[1]} " in p
                 for p in _g7_problems(per_run[:fed[0]] + [_g7_scripts_run("echo skipped")] + per_run[fed[0] + 1:], have, NOT_RUN)):
        bad.append(f"G7 反证没红: 把跑 {fed[1]} 的那一步改成 echo skipped 之后, G7 还是绿的")
    for label, new_run in (("改成 echo skipped", "echo skipped"),
                           ("只留在注释里", f"true  # python {n}")):
        mutated = per_run[:idx] + [_g7_scripts_run(new_run)] + per_run[idx + 1:]
        if not any(f"scripts/{n} " in p for p in _g7_problems(mutated, have, NOT_RUN)):
            bad.append(f"G7 反证没红: 把跑 {n} 的那一行{label}之后, G7 还是绿的")
    gone = "check_g7_selftest_gone.py"                                # 造一条, NOT_RUN 哪天清空了也照样测
    if not any(f"NOT_RUN 里的 {gone} 已经不在" in p for p in _g7_problems(per_run, have, {**NOT_RUN, gone: "反证"})):
        bad.append("G7 反证没红: NOT_RUN 里登记了一个 scripts/ 里没有的文件, G7 还是绿的")
    if not any(f"NOT_RUN 里的 {n} 其实已经有步骤在跑" in p
               for p in _g7_problems(per_run, have, {**NOT_RUN, n: "反证"})):
        bad.append(f"G7 反证没红: 把正在跑的 {n} 写进 NOT_RUN 之后, G7 还是绿的")
    # RUN_BY: 全用造的, 不靠真文件
    rb, both = {"check_x.py": "check_r.py"}, {"check_x.py", "check_r.py"}
    if _g7_run_by_problems({"check_r.py"}, both, rb, lambda _: _G7_SUBPROC_YES):
        bad.append(f"G7 反证: 这种子进程调用应该算带着跑了 check_x.py, 却没认出来: {_G7_SUBPROC_YES!r}")
    if not _g7_run_by_problems(set(), both, rb, lambda _: _G7_SUBPROC_YES):
        bad.append("G7 反证没红: RUN_BY 的带跑脚本自己没步骤在跑, G7 还是绿的")
    bad += [f"G7 反证没红: 带跑脚本里只有这样的 check_x.py, G7 还是绿的: {s!r}"
            for s in _G7_SUBPROC_NO if not _g7_run_by_problems({"check_r.py"}, both, rb, lambda _, s=s: s)]
    return bad


def check_guards_invoked(verbose: bool = True) -> list[str]:
    runs: list[str] = []
    for f in sorted((ROOT / ".github" / "workflows").glob("*.y*ml")):
        wf = yaml.load(f.read_text(encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
        for job in (wf.get("jobs") or {}).values():
            for st in (job or {}).get("steps") or []:
                if isinstance(st, dict) and isinstance(st.get("run"), str):
                    runs.append(st["run"])
    per_run = [_g7_scripts_run(r) for r in runs]
    have = {p.name for p in (ROOT / "scripts").glob("check_*.py")}
    moved = {f"ci/{p.name}" for p in (ROOT / "scripts" / "ci").glob("*") if p.suffix in (".py", ".sql")}
    called = set().union(*per_run)
    problems = _g7_problems(per_run, have | moved, NOT_RUN)
    problems += _g7_run_by_problems(called, have, RUN_BY,
                                    lambda name: (ROOT / "scripts" / name).read_text(encoding="utf-8"))
    bad = _g7_selftest(runs, per_run, have | moved)
    if verbose:
        n_cases = len(_G7_COUNTS) + len(_G7_IGNORES) + len(_G7_STDIN_COUNTS) + len(_G7_STDIN_IGNORES) + 5 + 2 + len(_G7_SUBPROC_NO)
        print(f"  G7 {len(have)} 个 check_*.py, {len(have & called)} 个有步骤在跑, "
              f"{len(NOT_RUN)} 个登记为不在 CI 跑(其中 {len(RUN_BY)} 个由别的脚本带着跑); "
              f"scripts/ci/ {len(moved)} 份, {len(moved & called)} 份有步骤在跑; 反证 {n_cases} 条"
              + ("都按预期" if not bad else f"有 {len(bad)} 条不对"))
    return problems + bad


# ══════════════════════════════════════════════════════════════════════
# G8 · Railway 路径过滤(watchPatterns)不许把服务运行时要用的路径排除掉
# ══════════════════════════════════════════════════════════════════════
#
# 2026-12-02 (S-24, D-195): 本仓有三个 Railway 服务(librarian、worker、onboarder)。以前三个都没有 watchPatterns,
# main 上任何合并(只改 DECISIONS.md 的也算)都让三个服务重新部署; features-sync 最长 240 分钟一直占着 worker,
# 合并会把它半路打断。现在三个都写成「第一条 ** 全包含, 后面逐条排除运行时不读的路径」。
# 2026-12-08 (S-27 PR-a) & 2026-12-10 (S-27 PR-c): Railway 2027-01-01 起不读仓库里的 railway.json, 设置已全部搬进
# 每个服务自己的 Railway 服务设置。
#   · librarian、tv-worker、onboarder: 各自的 railway.json 均已删除, 三个服务只按 Railway 服务设置部署。
#     仓库里留一份 Railway 不读的抄本 (RAILWAY_RECORD), 这条读抄本里三个服务的 build.watchPatterns。
#   · 仓库根以及 worker/、onboarder/ 下不许再有 railway.json 或 railway.toml (RAILWAY_ROOT_FILES), 有就判红。
#     Railway 会自动读仓库根的配置文件, 三个服务都可能误读成 librarian 或过时配置。反证 (_g8_root_selftest) 在临时目录里
#     逐个放回这 6 处, 都得红; 空目录得绿。
# 排除少了只是回到以前(每次都部署); 排除多了才是事故: 代码改了却不部署, 线上一直跑旧版, /health 又不报提交号,
# 没有任何症状。这条钉的是后一种:
#   · 抄本里的三个服务 (RECORD_SERVICES) 都有 build.watchPatterns, 第一条是 **, 后面每一条都是否定(! 开头);
#     抄本读不出来、或者缺少任一服务, 也算不过;
#   · 每条否定只许 !/名字 和 !/名字/** 两种(白名单, WATCH_NEG_STEM): 从仓库根写起, 名字的每一段只由字母、数字、
#     点、下划线、连字符组成, 且不是 . 或 ..。!**/*.md、!/*.md、!README.md 这类写法会把 prompts/ 和各服务目录下的
#     同名文件一起排除; 反斜杠、花括号、@( ) 这类写法在有的匹配器里能拼出 prompts 却躲过下面那条名字检查
#     (2026-12-02 复审: !/pro\mpts 在 git 下就是 /prompts), 所以按白名单拦, 不按「不带通配符」拦;
#   · 否定里不出现运行时要用的名字(WATCH_RUNTIME)。
# 反证每次都跑(_g8_selftest): 上面每种改坏各造一份, 都得红; 一份好的得绿。
#
# 挡【不】住:
#   · Railway 实际怎么解释这些模式。它的匹配器不开源, CI 里试不了。2026-12-02 本地拿 git、node-ignore、pathspec、
#     minimatch、picomatch 把仓库里每个文件过了一遍: ** 在每一种里都全包含(/** 在「模式不处理开头的斜杠」的实现里
#     一个文件都匹配不上, 所以不用它); 目录只写 !/x/** 时 git 和 node-ignore 不认(目录本身还算命中),
#     只写 !/x 时逐个文件匹配的实现不认, 所以每个目录两条都写。上线后照 OPEN-ITEMS S-24 的三步核。
#   · 哪天服务开始读被排除的路径(docs/、data-analysis/、dashboard/、.github/、仓库根的 .md): 这条不看代码。
#     给三个服务或 worker 跑的脚本加读文件的代码时, 这几处不能读; 要读就先把那条排除删掉。
#     已知例外 (D-207, 2026-12-09): annotate_essence_pass 读 data-analysis/gate3/ 的闸三冻结文件, worker 的
#     /annotate-essence 也跑它。没删 data-analysis/ 的排除: 没有工作流调这个端点 (夜跑、补标都是直跑), 冻结文件只在
#     另冻一版时改; 那时要用这个端点, 先手动 redeploy worker。
#   · 新加一个运行时目录、又有人把它排除: 不在 WATCH_RUNTIME 里的名字它不认识, 加目录时把名字补进来。
#   · 排除少了(文档改动照旧触发部署)不红; 每个目录是不是两条都写了也不查(少一条最多是排除不生效)。
#   · 抄本和 Railway 线上设置对不对得上: 这条不联网, 只看抄本。改设置先改 Railway(update-service 或网页后台),
#     再改抄本, 然后用 get-service-config 读回核对(S-27)。有人在网页后台给服务重新填了配置文件路径, 这条也看不到。
RAILWAY_CONFIGS: tuple[str, ...] = ()
RAILWAY_RECORD = "docs/railway-service-settings.json"   # Railway 不读; 名字不能是 railway.json / railway.toml
RECORD_SERVICES = ("librarian", "tv-worker", "onboarder")
RAILWAY_ROOT_FILES = (                                  # S-27 起仓库内这些位置一份都不许有 railway.json / railway.toml
    "railway.json",
    "railway.toml",
    "worker/railway.json",
    "worker/railway.toml",
    "onboarder/railway.json",
    "onboarder/railway.toml",
)
WATCH_ALL = "**"
WATCH_NEG_STEM = re.compile(r"/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*")
WATCH_RUNTIME = ("prompts", "scripts", "mappings", "schemas", "librarian", "worker", "onboarder",
                 "requirements", "railway.json", "service_auth", "relay_failover")


def _g8_problems(name: str, patterns) -> list[str]:
    """一份配置的 watchPatterns 哪里不对; [] = 没问题。"""
    if not isinstance(patterns, list) or not patterns or not all(isinstance(p, str) for p in patterns):
        return [f"{name}: build.watchPatterns 不在了, 或者不是非空的字符串数组。没有它, 纯文档的合并也会让这个服务"
                "重新部署(features-sync 在跑的时候会被半路打断)。"]
    problems = []
    if patterns[0] != WATCH_ALL:
        problems.append(f"{name}: watchPatterns 第一条是 {patterns[0]!r}, 应为 {WATCH_ALL!r}(全包含)。"
                        "否定只对前面已经包含进来的文件起作用; 第一条不是全包含, 没列到的代码改了就不部署。")
    for p in patterns[1:]:
        body = p[1:]
        stem = body[:-3] if body.endswith("/**") else body
        if not p.startswith("!"):
            problems.append(f"{name}: watchPatterns 里的 {p!r} 不是否定。只许「第一条 {WATCH_ALL} + 后面全是 ! 开头的排除」, "
                            "别的写法这条守卫判不了它会不会漏掉代码。")
        elif not WATCH_NEG_STEM.fullmatch(stem) or any(seg in (".", "..") for seg in stem.split("/")):
            problems.append(f"{name}: 排除 {p!r} 没有从仓库根写起, 或者带了通配符、反斜杠、括号这类字符。只许 !/名字 和 "
                            "!/名字/** 两种, 名字的每一段只由字母、数字、点、下划线、连字符组成, 且不是 . 或 ..: "
                            "别的写法会连 prompts/ 和各服务目录下的文件一起排除掉, 或者这条守卫判不了它排除了什么。")
        hit = [w for w in WATCH_RUNTIME if w in p.lower()]
        if hit:
            problems.append(f"{name}: 排除 {p!r} 碰到了服务运行时要用的 {' / '.join(hit)}。"
                            "这些路径改了必须重新部署, 不能排除。")
    return problems


_G8_GOOD = ["**", "!/README.md", "!/OPEN-ITEMS.md", "!/CURRENT_STATE.md", "!/docs", "!/docs/**",
            "!/data-analysis", "!/data-analysis/**", "!/.github", "!/.github/**"]
_G8_BAD = [
    None, [], ["**", 3],                                     # 没有 / 空 / 不是字符串
    ["/docs/**"], ["librarian/**", "worker/**"], ["/**", "!/docs"], ["!/docs", "**"],     # 第一条不是 **
    ["**", "docs/**"],                                       # 第二条不是否定
    ["**", "!**/*.md"], ["**", "!/*.md"], ["**", "!*.md"],   # 通配的排除: prompts/*.md 也没了
    ["**", "!README.md"], ["**", "!docs/**"], ["**", "!essence_annotator.md"],            # 没从根写起
    ["**", "!/**"], ["**", "!**"], ["**", "!/"], ["**", "!/docs/*"],                      # 全排除 / 半截通配
    ["**", "!/prompts"], ["**", "!/prompts/**"], ["**", "!/prompts/flywheel_librarian.md"],
    ["**", "!/scripts/**"], ["**", "!/scripts/README.md"], ["**", "!/mappings"], ["**", "!/schemas/**"],
    ["**", "!/librarian"], ["**", "!/librarian/README.md"], ["**", "!/worker/**"], ["**", "!/onboarder"],
    ["**", "!/requirements.txt"], ["**", "!/railway.json"], ["**", "!/service_auth.py"],
    ["**", "!/relay_failover.py"], ["**", "!/docs", "!/docs/**", "!/Prompts/**"],
    # 不在白名单里的字符(2026-12-02 复审): 名字检查认不出, 匹配器却可能当成 /prompts
    ["**", "!/pro\\mpts"], ["**", "!/pro\\mpts/**"], ["**", "!/{p,x}rompt{s,}"], ["**", "!/@(prompt)s"],
    ["**", "!/."], ["**", "!/.."], ["**", "!/docs/.."], ["**", "!//"], ["**", "!/docs/"],   # 不是一个名字
]


def _g8_selftest() -> list[str]:
    bad = [f"G8 反证没红: 这样的 watchPatterns 应该判红, 却过了: {pats!r}"
           for pats in _G8_BAD if not _g8_problems("selftest", pats)]
    if _g8_problems("selftest", _G8_GOOD):
        bad.append(f"G8 反证: 这样的 watchPatterns 应该过, 却判红了: {_G8_GOOD!r}")
    return bad


def _g8_root_problems(root: Path) -> list[str]:
    """仓库里有没有已废弃的 Railway Config-as-Code 配置文件; [] = 没有。"""
    return [f"仓库里又有了 {n} —— S-27 起三个 TV 服务全部只按 Railway 服务设置部署, 禁止再放 railway.json / railway.toml "
            f"(仓库根的文件还会被 Railway 自动读取、把三个服务都跑偏)。改设置就改 Railway 服务设置, 再改抄本 {RAILWAY_RECORD}(S-27)"
            for n in RAILWAY_ROOT_FILES if (root / n).exists()]


def _g8_root_selftest() -> list[str]:
    """反证: 空目录得绿; 任一禁止位置放一份 railway.json 或 railway.toml 得红。"""
    bad = []
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        if _g8_root_problems(root):
            bad.append("G8 反证: 空目录应该过, 却判红了")
        for n in RAILWAY_ROOT_FILES:
            p = root / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("{}", encoding="utf-8")
            if not _g8_root_problems(root):
                bad.append(f"G8 反证没红: 仓库放了 {n}, 应该判红, 却过了")
            p.unlink()
    return bad


def _g8_watch(name: str, cfg, problems: list[str], counts: list[int]) -> None:
    """一份配置(或抄本里的一个服务)的 build.watchPatterns 交给 _g8_problems 判。"""
    build = cfg.get("build") if isinstance(cfg, dict) else None
    pats = build.get("watchPatterns") if isinstance(build, dict) else None
    problems += _g8_problems(name, pats)
    counts.append(len(pats) - 1 if isinstance(pats, list) and pats else 0)


def check_watch_patterns(verbose: bool = True) -> list[str]:
    problems: list[str] = []
    counts: list[int] = []
    for name in RAILWAY_CONFIGS:
        f = ROOT / name
        try:
            cfg = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{name} 读不出来({type(exc).__name__}) —— 少一份这条就守不到它")
            continue
        _g8_watch(name, cfg, problems, counts)
    try:
        record = json.loads((ROOT / RAILWAY_RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        problems.append(f"{RAILWAY_RECORD} 读不出来({type(exc).__name__}) —— {' / '.join(RECORD_SERVICES)} 的路径过滤"
                        "只在 Railway 服务设置里, 这份是它的抄本; 读不到这条就守不到它")
    else:
        for svc in RECORD_SERVICES:
            entry = record.get(svc) if isinstance(record, dict) else None
            if not isinstance(entry, dict):
                problems.append(f"{RAILWAY_RECORD} 里没有 {svc} 这一项(或者不是对象) —— 它的路径过滤只在 Railway "
                                "服务设置里, 抄本里没有这条就守不到它")
                continue
            _g8_watch(f"{RAILWAY_RECORD} 的 {svc}", entry, problems, counts)
    root_problems = _g8_root_problems(ROOT)
    problems += root_problems
    bad = _g8_selftest() + _g8_root_selftest()
    if verbose:
        print(f"  G8 抄本里 {len(RECORD_SERVICES)} 个服务 ({' / '.join(RECORD_SERVICES)}), 第一条全包含, "
              f"排除各 {' / '.join(map(str, counts))} 条; 禁止的 {len(RAILWAY_ROOT_FILES)} 处 railway.json/toml "
              + ("都没有" if not root_problems else f"有 {len(root_problems)} 份") + "; "
              f"反证 {len(_G8_BAD) + 1 + len(RAILWAY_ROOT_FILES) + 1} 条" + ("都按预期" if not bad else f"有 {len(bad)} 条不对"))
    return problems + bad


CHECKS = {"g1": ("数据流向图", check_map),
          "g2": ("ci.yml 内联棘轮", check_ci_ratchet),
          "g3": ("灯登记册", check_lights),
          "g4": ("features 批大小与实测记录", check_features_batch),
          "g5": ("投流列不得映指标列", check_promo_not_metric),
          "g6": ("ci.yml 体积棘轮", check_ci_size),
          "g7": ("每个 check_*.py 都有步骤在跑", check_guards_invoked),
          "g8": ("Railway 路径过滤不排除运行时路径", check_watch_patterns)}





def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=sorted(CHECKS), default=None,
                    help="只跑一条(写反证时用)")
    args = ap.parse_args()

    keys = [args.only] if args.only else list(CHECKS)
    all_problems: list[tuple[str, str]] = []
    for k in keys:
        label, fn = CHECKS[k]
        for p in fn():
            all_problems.append((k.upper(), p))

    if all_problems:
        print()
        for k, p in all_problems:
            print(f"❌ {k}: {p}")
        print(f"\n{len(all_problems)} 条不过。")
        return 1
    print(f"\n✅ {len(keys)} 条全过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
