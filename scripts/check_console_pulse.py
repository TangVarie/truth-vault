#!/usr/bin/env python3
"""CI 守卫: /console 写作台那盏灯和「端口在线」(批 4 ⑥; D-170 工程第 8 条 / AU-S7b)。只读盘上文件, 只用标准库, 不连库。

v_dash_system_pulse 第 7 版 (schemas/dashboard_views_v7_pulse_desk.sql) 要 owner 跑; 看板代码要在跑之前、之后都能用。
CI 没有看板的构建和 node, 看板这一半只能静态钉: 下面每一节钉一个「改坏了 CI 照样绿、/console 却坏了或悄悄变了」的地方。

  §1 v7 的视图: 前 18 列的表达式和别名跟 v5 一个一个一样 (顺序也一样), 后 6 列是新列、顺序固定; 用 CREATE OR REPLACE,
     没有 DROP VIEW (DROP 会让 Supabase 的默认授权把 anon 的写权限发回来); v5 文件头写着「已被 v7 接替」;
     文件最后一句是 COMMIT 之后的回读 (Supabase SQL Editor 只显示最后一个结果; 放在 COMMIT 前面 owner 只看到「没有行」)
  §2 dashboard/lib/dashboard-data.ts: pulse.v7 只在这一行真有 desk_state 这个键时才建 (看键在不在, 不看真假);
     三个状态词都过 portState(), 认不出的一律当 "none" (不算在线); 篇数和两个时间各读各的列
  §3 dashboard/app/console/page.tsx (锚点注释之间逐字核):
     · 旧灯那一段原样: 6 个端口、在线数还是那 6 个累计数里 > 0 的个数、分母 7 —— 读不到新列时 /console 和今天一字不差
     · 新灯那一段: 在线只数 desk_state / sync_run_state / snaps_state 这三个心跳里 === "online" 的, 分母 = 这三个;
       写作台、飞书投放表、指标快照三个端口各用自己的状态上色, 都在前 5 个 (LiveMonitor 只显示前 5 个); 别的端口灰色不判;
       五个端口各显示自己的那个时间 / 数 (写作台 = desk_sync_last + 血缘篇数, 飞书 = sync_run_last, 快照 = snaps_last,
       ssll = ssll_last; essence 保留 kind "parse", LiveMonitor 靠它显示标注进度)
       新灯时多一个「经验卡」数 (命中检测那个端口拿掉了, 经验卡的数不能丢)
     · 接线: 有 v7 用新灯、没有用旧灯; LiveMonitor 的 total 不写死
  §4 对外的 /board、首页、LiveMonitor、public-board-adjustments 一个字都不提 v7 的新列 (对外页面不动)
  §5 死组件 SystemStatus.tsx 不在了; 看板代码 (app / components / lib) 不读 aw_n / aw_last (通道 2 退役后是死的)
  §6 接线和记录: scripts/README.md Step 0b 列了 v7 (在收 v_dash_* 写权限之后、工作台之前, 同 CI); verify_supabase_state.sql
     有 #113 (数这 6 列, 期望 6); check_verify_rows_pg.py 的 §0 底数里有 ("113", "6"); ci.yml 的 sql job 在
     「Apply workbench v1」之前有一条 psql 连着跑 夹具前半 → v7 两遍 → 夹具后半; 这一步和 python job 那一步都不许
     continue-on-error / if: (那样红了也不挡)
挡【不】住:
  · 看板真渲染出来什么样 (CI 没有 node): 合并前本机 npm run typecheck / build, 合并后 Vercel 预览对着生产看一眼。
  · v7 的状态在库里算得对不对: 那是 scripts/check_dash_pulse_v7.sql (sql job) 的事, 36 / 72 小时边界、三个心跳的取法都在那里。
  · 生产上跑没跑 v7: verify #113。
用法:
    python check_console_pulse.py             # 查本仓, 再跑一遍反证 (CI 就这一行)
    python check_console_pulse.py --selftest  # 只跑反证: 每一种改坏都必须红
退出码: 0 = 全过; 1 = 不过。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V5 = "schemas/dashboard_views_v5_pulse.sql"
V7 = "schemas/dashboard_views_v7_pulse_desk.sql"
DATA = "dashboard/lib/dashboard-data.ts"
CONSOLE = "dashboard/app/console/page.tsx"
PUBLIC = ("dashboard/app/board/page.tsx", "dashboard/app/page.tsx", "dashboard/components/LiveMonitor.tsx",
          "dashboard/lib/public-board-adjustments.ts")
SYSTEM_STATUS = "dashboard/components/SystemStatus.tsx"
README = "scripts/README.md"
VERIFY = "scripts/verify_supabase_state.sql"
VERIFY_PG = "scripts/check_verify_rows_pg.py"
CI = ".github/workflows/ci.yml"
DASH_DIRS = ("dashboard/app", "dashboard/components", "dashboard/lib")

NEW_COLS = ["desk_lineage_n", "desk_sync_last", "sync_run_last", "desk_state", "sync_run_state", "snaps_state"]
HEARTBEAT = {"写作台": "desk_state", "飞书投放表": "sync_run_state", "指标快照": "snaps_state"}
# §3 新灯五个端口各显示什么: (tsFmt 里的时间, 正好这几个; 必须有的片段)。换了端口、换了时间、丢了 kind "parse" 都红
PORT_SHOWS = {
    "写作台": (["v7.desk_sync_last"], ["comma(v7.desk_lineage_n)"]),
    "飞书投放表": (["v7.sync_run_last"], ["comma(pulse?.feishu_n ?? o.notes)"]),
    "指标快照": (["pulse?.snaps_last"], ["comma(pulse?.snaps_n ?? 0)"]),
    "essence 解析": ([], ['kind: "parse" as const', "comma(pulse?.annotated_n ?? o.essence)"]),
    "ssll 资产库": (["pulse?.ssll_last"], ["comma(pulse?.ssll_n ?? 0)"]),
}
READBACK_RE = re.compile(r"commit\s*;\s*select\s+desk_lineage_n\s*,\s*desk_state\s*,\s*sync_run_state\s*,\s*snaps_state\s+"
                         r"from\s+public\.v_dash_system_pulse\s*;\s*$", re.I)

# §2 dashboard-data.ts 里必须逐字有的几行 (空白不计)
DATA_LINES = [
    'export type PortState = "online" | "stale" | "down" | "none";',
    'const PORT_STATES: readonly string[] = ["online", "stale", "down", "none"];',
    'const portState = (x: unknown): PortState => (typeof x === "string" && PORT_STATES.includes(x) ? (x as PortState) : "none");',
    'v7: Object.prototype.hasOwnProperty.call(r, "desk_state") ?',
    'desk_lineage_n: num(r.desk_lineage_n), desk_sync_last: r.desk_sync_last ?? null, sync_run_last: r.sync_run_last ?? null,',
    'desk_state: portState(r.desk_state), sync_run_state: portState(r.sync_run_state), snaps_state: portState(r.snaps_state),',
]
# §3 旧灯: 批 4 之前 /console 的那几行, 一字不差 (只有变量名从 livePorts / onlinePorts / 写死的 7 换成 legacy*)
LEGACY_LINES = [
    'const legacyPorts = [',
    '{ name: "飞书投放表", color: LIME, val: `已接入 ${comma(pulse?.feishu_n ?? o.notes)} 条` },',
    '{ name: "ssll 资产库", color: LIME, val: `已回流 ${comma(pulse?.ssll_n ?? 0)} 条` },',
    '{ name: "指标快照", color: LIME, val: `${comma(pulse?.snaps_n ?? 0)} 快照` },',
    '{ name: "essence 解析", kind: "parse" as const, color: LAV, val: `已标注 ${comma(pulse?.annotated_n ?? o.essence)}/${comma(o.notes)}` },',
    '{ name: "命中检测", color: CORAL, val: `${comma(o.baokuanReal)} 爆款判级` },',
    '{ name: "autowriter · 馆员", color: LIME, val: `${comma(o.cards)} 经验卡可借` },',
    '];',
    'const legacyOnline = [pulse?.feishu_n, pulse?.ssll_n, pulse?.snaps_n, pulse?.annotated_n, o.baokuanReal, o.cards]'
    '.filter((x) => (x ?? 0) > 0).length;',
    'const legacyTotal = 7;',
]
V7_LINES = [
    'const v7 = pulse?.v7 ?? null;',
    'const heartbeat = v7 ? [v7.desk_state, v7.sync_run_state, v7.snaps_state] : [];',
]
WIRING_LINES = [
    'const livePorts = v7 ? v7Ports : legacyPorts;',
    'const onlinePorts = v7 ? heartbeat.filter((s) => s === "online").length : legacyOnline;',
    'const portsTotal = v7 ? heartbeat.length : legacyTotal;',
    '...(v7 ? [{ k: "经验卡", v: comma(o.cards) }] : []),',
    'const STATE_COLOR: Record<PortState, string> = { online: LIME, stale: OLIVE, down: CORAL, none: MUTE };',
    'const STATE_WORD: Record<PortState, string> = { online: "在线", stale: "陈旧", down: "掉线", none: "无信号" };',
]
ANCHORS = ("// [console-ports:legacy:begin]", "// [console-ports:legacy:end]", "// [console-ports:v7:begin]", "// [console-ports:v7:end]")
PUBLIC_BANNED = re.compile(r"\bv7\b|PulseV7|" + "|".join(NEW_COLS))
AW_DEAD = re.compile(r"\baw_(?:n|last)\b")
CI_RUN = ("run: psql -v ON_ERROR_STOP=1 -q -f scripts/check_dash_pulse_v7_setup.sql -f schemas/dashboard_views_v7_pulse_desk.sql "
          "-f schemas/dashboard_views_v7_pulse_desk.sql -f scripts/check_dash_pulse_v7.sql")
CI_RUN_PY = "run: python check_console_pulse.py"


def _flat(s: str) -> str:
    return " ".join(s.split())


# ── §1 SQL 小工具: 去注释 (引号和 $$ 里的不动), 找视图正文, 按第 0 层逗号切 select 列表 ──────────────────────
def strip_sql_comments(text: str) -> str:
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "'":
            j = i + 1
            while j < n:
                if text[j] == "'" and text[j + 1:j + 2] == "'":
                    j += 2
                    continue
                if text[j] == "'":
                    break
                j += 1
            out.append(text[i:j + 1])
            i = j + 1
        elif c == "$":
            m = re.match(r"\$[A-Za-z_]*\$", text[i:])
            if m:
                end = text.find(m.group(0), i + len(m.group(0)))
                end = n if end < 0 else end + len(m.group(0))
                out.append(text[i:end])
                i = end
            else:
                out.append(c)
                i += 1
        elif text.startswith("--", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(c)
            i += 1
    return "".join(out)


VIEW_RE = re.compile(r"create\s+or\s+replace\s+view\s+public\.v_dash_system_pulse\s+with\s*\(\s*security_invoker\s*=\s*false\s*\)"
                     r"\s+as\s+(.*?);", re.S | re.I)


def _depth0(body: str):
    """逐字符走正文, 给出 (位置, 字符, 括号层数), 跳过单引号字符串。"""
    depth, i, n = 0, 0, len(body)
    while i < n:
        c = body[i]
        if c == "'":
            j = body.find("'", i + 1)
            while j >= 0 and body[j + 1:j + 2] == "'":
                j = body.find("'", j + 2)
            i = n if j < 0 else j + 1
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        yield i, c, depth
        i += 1


def select_items(body: str) -> list[tuple[str, str]]:
    """视图正文最外层 (第 0 层) 最后一个 SELECT 的列表 → [(表达式, 别名)]; 表达式只压空白、转小写。"""
    low = body.lower()
    sel = [i for i, _c, d in _depth0(body) if d == 0 and re.match(r"select\b", low[i:]) and (i == 0 or not low[i - 1].isalnum())]
    if not sel:
        return []
    start = sel[-1] + len("select")
    items, cur = [], start
    for i, c, d in _depth0(body):
        if i < start:
            continue
        if d == 0 and c == ",":
            items.append(body[cur:i])
            cur = i + 1
        elif d == 0 and re.match(r"from\b", low[i:]) and not low[i - 1].isalnum() and low[i - 1] != "_":
            break
    else:
        i = len(body)
    items.append(body[cur:i])
    out = []
    for it in items:
        f = _flat(it).lower()
        m = re.search(r"\s+as\s+([a-z_][a-z0-9_]*)$", f)
        out.append((f[:m.start()] if m else f, m.group(1) if m else ""))
    return out


def s1_sql(files: dict[str, str]) -> list[str]:
    fails = []
    v5t, v7t = strip_sql_comments(files[V5]), strip_sql_comments(files[V7])
    m5, m7 = VIEW_RE.search(v5t), VIEW_RE.search(v7t)
    if not m5 or not m7:
        return ["§1 找不到 create or replace view public.v_dash_system_pulse with (security_invoker = false) as … ; "
                f"(v5: {'有' if m5 else '没有'}, v7: {'有' if m7 else '没有'})"]
    i5, i7 = select_items(m5.group(1)), select_items(m7.group(1))
    if len(i5) != 18:
        fails.append(f"§1 v5 解析出 {len(i5)} 列, 应是 18 (解析坏了还是 v5 被改了?)")
    if i7[:18] != i5:
        bad = [k + 1 for k, (a, b) in enumerate(zip(i7[:18], i5)) if a != b]
        fails.append(f"§1 v7 的前 18 列和 v5 不一样 (第 {bad or '列数'} 列): CREATE OR REPLACE 要求原样保留, 看板也按这些名字读")
    if [a for _e, a in i7[18:]] != NEW_COLS:
        fails.append(f"§1 v7 的后 {len(i7) - 18} 列应正好是 {NEW_COLS} (顺序固定), 实际 {[a for _e, a in i7[18:]]}")
    if re.search(r"\bdrop\s+view\b", v7t, re.I):
        fails.append("§1 v7 里有 DROP VIEW: 重建会让 Supabase 默认授权把 anon 的写权限发回来, 只许 CREATE OR REPLACE")
    if "已被 dashboard_views_v7_pulse_desk.sql 接替" not in files[V5]:
        fails.append("§1 v5 文件头要写「已被 dashboard_views_v7_pulse_desk.sql 接替」(跑过 v7 再单独跑 v5 会报错)")
    if not READBACK_RE.search(v7t):
        fails.append("§1 v7 的最后一句要是 COMMIT 之后的回读 select desk_lineage_n, desk_state, sync_run_state, snaps_state "
                     "from public.v_dash_system_pulse; (SQL Editor 只显示最后一个结果, 放在 COMMIT 前面 owner 什么都看不到)")
    return fails


def s2_data(files: dict[str, str]) -> list[str]:
    t = _flat(files[DATA])
    fails = [f"§2 dashboard-data.ts 少了这一行 (或被改了): {ln}" for ln in DATA_LINES if _flat(ln) not in t]
    v7_keys = re.findall(r"\bv7\s*:\s*([^\s,;]+)", t)
    if sorted(v7_keys) != sorted(["Object.prototype.hasOwnProperty.call(r", "PulseV7"]):
        fails.append(f"§2 dashboard-data.ts 里 v7: 只许出现在类型和那一处看键建对象的地方, 实际 {v7_keys}")
    return fails


def _between(text: str, a: str, b: str) -> str | None:
    i, j = text.find(a), text.find(b)
    if i < 0 or j < 0 or j < i or text.count(a) != 1 or text.count(b) != 1:
        return None
    return text[i + len(a):j]


def _code_lines(block: str) -> list[str]:
    return [ln.strip() for ln in block.splitlines() if ln.strip() and not ln.strip().startswith("//")]


def s3_console(files: dict[str, str]) -> list[str]:
    t = files[CONSOLE]
    legacy = _between(t, ANCHORS[0], ANCHORS[1])
    v7 = _between(t, ANCHORS[2], ANCHORS[3])
    if legacy is None or v7 is None:
        return ["§3 console/page.tsx 的四个锚点注释 (旧灯 / 新灯各一对) 不全、不唯一或顺序反了"]
    fails = []
    if [_flat(x) for x in _code_lines(legacy)] != [_flat(x) for x in LEGACY_LINES]:
        fails.append("§3 旧灯那一段和批 4 之前的 /console 不一样了 (6 个端口 / 6 个累计数 / 分母 7): 读不到新列时 /console 会变")
    lines = [_flat(x) for x in _code_lines(v7)]
    for ln in V7_LINES:
        if _flat(ln) not in lines:
            fails.append(f"§3 新灯那一段少了这一行 (或被改了): {ln}")
    arr = re.search(r"const v7Ports = v7\s*\?\s*\[(.*?)\]\s*:\s*\[\];", v7, re.S)
    if not arr:
        fails.append("§3 新灯那一段找不到 const v7Ports = v7 ? [ … ] : [];")
    else:
        entries = [e for e in re.split(r"\n\s*(?=\{ name:)", arr.group(1)) if e.strip().startswith("{ name:")]
        names = [re.match(r'\{ name: "([^"]+)"', e.strip()).group(1) for e in entries]
        if len(entries) > 5:
            fails.append(f"§3 新灯有 {len(entries)} 个端口: LiveMonitor 只显示前 5 个, 多的看不见")
        for name, col in HEARTBEAT.items():
            if name not in names:
                fails.append(f"§3 新灯里没有「{name}」端口")
                continue
            k = names.index(name)
            e = _flat(entries[k])
            if k >= 5:
                fails.append(f"§3「{name}」排在第 {k + 1} 个: LiveMonitor 只显示前 5 个")
            if f"color: STATE_COLOR[v7.{col}]" not in e or f"STATE_WORD[v7.{col}]" not in e:
                fails.append(f"§3「{name}」要用 v7.{col} 上色、写状态词")
        for name, e in zip(names, entries):
            if name not in HEARTBEAT and ("STATE_COLOR" in e or "color: MUTE" not in _flat(e)):
                fails.append(f"§3「{name}」不是三个心跳之一, 要灰色 (MUTE) 不判")
        if sorted(names) != sorted(PORT_SHOWS):
            fails.append(f"§3 新灯的端口应正好是 {list(PORT_SHOWS)}, 实际 {names}")
        for name, e in zip(names, entries):
            if name not in PORT_SHOWS:
                continue
            ts, frags = PORT_SHOWS[name]
            e = _flat(e)
            got_ts = re.findall(r"tsFmt\(([^)]*)\)", e)
            if got_ts != ts:
                fails.append(f"§3「{name}」显示的时间应是 {ts}, 实际 {got_ts}")
            for fr in frags:
                if fr not in e:
                    fails.append(f"§3「{name}」少了 {fr}")
    flat_all = [_flat(x) for x in t.splitlines()]
    for ln in WIRING_LINES:
        if _flat(ln) not in flat_all:
            fails.append(f"§3 console/page.tsx 少了这一行 (或被改了): {ln}")
    if t.count("<LiveMonitor ") != 1 or "ports={livePorts}" not in t or "online={onlinePorts} total={portsTotal}" not in t:
        fails.append("§3 LiveMonitor 要正好一处, 吃 ports={livePorts}、online={onlinePorts} total={portsTotal} (分母不写死)")
    if re.search(r"""from\s+["']@/(app/board|lib/public-board-adjustments)""", t):
        fails.append("§3 /console 不许从 /board 或对外合成层引东西 (TV-04)")
    return fails


def s4_public(files: dict[str, str]) -> list[str]:
    return [f"§4 对外的 {p} 提到了 v7 的新列 ({PUBLIC_BANNED.search(files[p]).group(0)}): 对外页面这次不动"
            for p in PUBLIC if PUBLIC_BANNED.search(files[p])]


def s5_dead(files: dict[str, str]) -> list[str]:
    fails = []
    if SYSTEM_STATUS in files:
        fails.append("§5 SystemStatus.tsx 又回来了: 它是没人引的死组件, 那句「autowriter 已接 · 待流」就出在它这里")
    for p, t in sorted(files.items()):
        if p.startswith(DASH_DIRS) and AW_DEAD.search(t):
            fails.append(f"§5 {p} 读了 aw_n / aw_last: 通道 2 退役 (D-038) 之后这两列是死的")
    return fails


def s6_wiring(files: dict[str, str]) -> list[str]:
    fails = []
    m0b = re.search(r"# Step 0b ·.*?(?=\n# Step 1)", files[README], re.S)
    order = re.findall(r"schemas/([A-Za-z0-9_]+\.sql)", m0b.group(0)) if m0b else []
    want = ["security_revoke_anon_write_dash_views.sql", "dashboard_views_v7_pulse_desk.sql", "workbench_v1.sql"]
    if not all(w in order for w in want) or [x for x in order if x in want] != want:
        fails.append("§6 scripts/README.md Step 0b 要列 dashboard_views_v7_pulse_desk.sql, 在收 v_dash_* 写权限之后、workbench_v1 之前")
    row = re.search(r"SELECT '113',(.*?)(?=\nUNION ALL|\n\)\nSELECT)", files[VERIFY], re.S)
    if not row:
        fails.append("§6 verify_supabase_state.sql 没有 #113")
    else:
        body = row.group(1)
        inlist = re.search(r"column_name IN \(([^)]*)\)", body)
        got = sorted(re.findall(r"'([a-z_]+)'", inlist.group(1))) if inlist else []
        if got != sorted(NEW_COLS) or "table_name = 'v_dash_system_pulse'" not in body or not re.search(r"\n\s*'6',\n", body):
            fails.append("§6 verify #113 要数 v_dash_system_pulse 上那 6 个新列名, 期望 '6'")
    if not re.search(r'\("113",\s*"6"\)', files[VERIFY_PG]):
        fails.append('§6 check_verify_rows_pg.py 的 §0 底数里要有 ("113", "6")')
    ci = files[CI]
    sql_at, wb_at = ci.find("\n  sql:\n"), ci.find("\n      - name: Apply workbench v1")
    hits = [m.start() for m in re.finditer(r"(?m)^\s+" + re.escape(CI_RUN) + r"\s*$", ci)]
    if len(hits) != 1 or not (0 <= sql_at < hits[0] < wb_at):
        fails.append("§6 ci.yml 的 sql job 要在「Apply workbench v1」之前有一条 (只一条): " + CI_RUN)
    py_hits = [m.start() for m in re.finditer(r"(?m)^\s+" + re.escape(CI_RUN_PY) + r"\s*$", ci)]
    for label, at in (("sql job 的 v7 那一步", hits), ("python job 的 check_console_pulse 那一步", py_hits)):
        if len(at) != 1:
            if label.startswith("python"):
                fails.append(f"§6 ci.yml 要正好一处 {CI_RUN_PY} (实际 {len(at)} 处)")
            continue
        block = _step_block(ci, at[0])
        if re.search(r"(?m)^\s+(continue-on-error|if)\s*:", block):
            fails.append(f"§6 ci.yml {label} 不许带 continue-on-error / if: (红了也不挡、或者悄悄不跑)")
    return fails


def _step_block(ci: str, pos: int) -> str:
    """pos 所在的那一个 step: 从它前面最近的 `      - ` 到下一个 `      - `。"""
    a = ci.rfind("\n      - ", 0, pos)
    b = ci.find("\n      - ", pos)
    return ci[a:b if b >= 0 else len(ci)]


SECTIONS = (s1_sql, s2_data, s3_console, s4_public, s5_dead, s6_wiring)


def check(files: dict[str, str]) -> list[str]:
    out: list[str] = []
    for s in SECTIONS:
        out += s(files)
    return out


def load() -> dict[str, str]:
    files = {}
    for p in (V5, V7, DATA, CONSOLE, *PUBLIC, README, VERIFY, VERIFY_PG, CI):
        files[p] = (ROOT / p).read_text(encoding="utf-8")
    for d in DASH_DIRS:
        for f in sorted((ROOT / d).rglob("*")):
            if f.suffix in (".ts", ".tsx") and f.is_file():
                files.setdefault(str(f.relative_to(ROOT)), f.read_text(encoding="utf-8"))
    return files


# ── 反证: 每一条在内存里改坏一处, 必须红在对的那一节 ────────────────────────────────────────────────
def _sub(path: str, old: str, new: str, count: int = 1):
    def f(files: dict[str, str]) -> dict[str, str]:
        if old not in files[path]:
            raise SystemExit(f"selftest 前提不成立: {path} 里找不到 {old[:80]!r}")
        return {**files, path: files[path].replace(old, new, count)}
    return f


def _add(path: str, text: str):
    return lambda files: {**files, path: text}


def _move_desk_to_sixth(files: dict[str, str]) -> dict[str, str]:
    t = files[CONSOLE]
    desk = re.search(r'\n(\s*)\{ name: "写作台",[^\n]*\n', t)
    t = t.replace(desk.group(0), "\n", 1)
    ssll = re.search(r'\n(\s*)\{ name: "ssll 资产库", color: MUTE,[^\n]*\n', t)   # 新灯那一段里的 ssll (旧灯里那个是 LIME)
    extra = f'{ssll.group(1)}{{ name: "命中检测", color: MUTE, val: `${{comma(o.baokuanReal)}} 爆款判级` }},\n'
    return {**files, CONSOLE: t.replace(ssll.group(0), ssll.group(0) + extra + desk.group(0)[1:], 1)}


MUTATIONS = [
    # §1
    ("v7 第 3 列改名 (last_ingest → last_ingested)", "§1", _sub(V7, "as last_ingest,", "as last_ingested,")),
    ("v7 前 18 列里两列调了顺序", "§1", _sub(V7, "  (select count(*)                  from truth_vault.notes where synced_to_aw_at is not null)      as aw_n,\n"
                                        "  (select max(synced_to_aw_at)      from truth_vault.notes)                                        as aw_last,\n",
                                        "  (select max(synced_to_aw_at)      from truth_vault.notes)                                        as aw_last,\n"
                                        "  (select count(*)                  from truth_vault.notes where synced_to_aw_at is not null)      as aw_n,\n")),
    ("v7 里 aw_n 的表达式改了 (数全部帖)", "§1", _sub(V7, "from truth_vault.notes where synced_to_aw_at is not null)      as aw_n",
                                                 "from truth_vault.notes)      as aw_n")),
    ("v7 新列改了名字", "§1", _sub(V7, "as sync_run_state,\n  case when hb.snaps_utc", "as sync_run_status,\n  case when hb.snaps_utc")),
    ("v7 新列换了顺序", "§1", _sub(V7, "  hb.desk_sync_last                                                                                 as desk_sync_last,\n"
                                     "  hb.sync_run_last                                                                                  as sync_run_last,\n",
                                     "  hb.sync_run_last                                                                                  as sync_run_last,\n"
                                     "  hb.desk_sync_last                                                                                 as desk_sync_last,\n")),
    ("v7 改成先 DROP VIEW 再建", "§1", _sub(V7, "create or replace view public.v_dash_system_pulse",
                                        "drop view if exists public.v_dash_system_pulse;\ncreate or replace view public.v_dash_system_pulse")),
    ("v5 文件头那句「已被 v7 接替」删了", "§1", _sub(V5, "已被 dashboard_views_v7_pulse_desk.sql 接替", "以后可能被接替")),
    ("回读挪回 COMMIT 前面 (SQL Editor 只显示 COMMIT 的结果)", "§1", lambda f: {**f, V7: _readback_before_commit(f[V7])}),
    ("回读删了", "§1", _sub(V7, "\nselect desk_lineage_n, desk_state, sync_run_state, snaps_state from public.v_dash_system_pulse;\n", "\n")),
    # §2
    ("dashboard-data 不看键, 无条件建 v7", "§2", _sub(DATA, 'v7: Object.prototype.hasOwnProperty.call(r, "desk_state")', "v7: true")),
    ("dashboard-data 看真假不看键 (r.desk_state ?)", "§2", _sub(DATA, 'v7: Object.prototype.hasOwnProperty.call(r, "desk_state")', "v7: r.desk_state")),
    ("认不出的状态词当 online", "§2", _sub(DATA, '(x as PortState) : "none")', '(x as PortState) : "online")')),
    ("状态词不过 portState, 原样透传", "§2", _sub(DATA, "desk_state: portState(r.desk_state)", "desk_state: r.desk_state")),
    ("PORT_STATES 多认一个词", "§2", _sub(DATA, '["online", "stale", "down", "none"];', '["online", "stale", "down", "none", "ok"];')),
    ("desk_sync_last 读成 sync_run_last", "§2", _sub(DATA, "desk_sync_last: r.desk_sync_last ?? null", "desk_sync_last: r.sync_run_last ?? null")),
    ("血缘篇数读成 feishu_n", "§2", _sub(DATA, "desk_lineage_n: num(r.desk_lineage_n)", "desk_lineage_n: num(r.feishu_n)")),
    # §3
    ("旧灯分母改成 6", "§3", _sub(CONSOLE, "const legacyTotal = 7;", "const legacyTotal = 6;")),
    ("旧灯在线数少数一个 (去掉 o.cards)", "§3", _sub(CONSOLE, "o.baokuanReal, o.cards].filter", "o.baokuanReal].filter")),
    ("旧灯那一段的锚点删了", "§3", _sub(CONSOLE, "  // [console-ports:legacy:begin]\n", "")),
    ("心跳里加上 ssll", "§3", _sub(CONSOLE, "[v7.desk_state, v7.sync_run_state, v7.snaps_state]",
                                 '[v7.desk_state, v7.sync_run_state, v7.snaps_state, pulse?.ssll_last ? "online" : "none"]')),
    ("心跳里拿掉指标快照", "§3", _sub(CONSOLE, "[v7.desk_state, v7.sync_run_state, v7.snaps_state]", "[v7.desk_state, v7.sync_run_state]")),
    ("陈旧也算在线", "§3", _sub(CONSOLE, 'heartbeat.filter((s) => s === "online")', 'heartbeat.filter((s) => s === "online" || s === "stale")')),
    ("不是掉线就算在线", "§3", _sub(CONSOLE, 'heartbeat.filter((s) => s === "online")', 'heartbeat.filter((s) => s !== "down")')),
    ("写作台挪到第 6 个 (被 slice(0, 5) 藏掉)", "§3", _move_desk_to_sixth),
    ("写作台用飞书同步的状态上色", "§3", _sub(CONSOLE, "color: STATE_COLOR[v7.desk_state]", "color: STATE_COLOR[v7.sync_run_state]")),
    ("ssll 也按状态上色", "§3", _sub(CONSOLE, '{ name: "ssll 资产库", color: MUTE,', '{ name: "ssll 资产库", color: STATE_COLOR[v7.snaps_state],')),
    ("写作台显示飞书同步的时间", "§3", _sub(CONSOLE, "tsFmt(v7.desk_sync_last)", "tsFmt(v7.sync_run_last)")),
    ("写作台的篇数写成飞书条数", "§3", _sub(CONSOLE, "血缘 ${comma(v7.desk_lineage_n)} 篇", "血缘 ${comma(pulse?.feishu_n ?? 0)} 篇")),
    ("指标快照显示 ssll 的时间", "§3", _sub(CONSOLE, "tsFmt(pulse?.snaps_last)", "tsFmt(pulse?.ssll_last)")),
    ("新灯 essence 丢了 kind parse (标注进度不显示)", "§3", _sub(CONSOLE, '{ name: "essence 解析", kind: "parse" as const, color: MUTE,',
                                                              '{ name: "essence 解析", color: MUTE,')),
    ("新灯 ssll 换成命中检测", "§3", _sub(CONSOLE, '{ name: "ssll 资产库", color: MUTE, val: `最近 ${tsFmt(pulse?.ssll_last)} · ${comma(pulse?.ssll_n ?? 0)} 条` },',
                                       '{ name: "命中检测", color: MUTE, val: `${comma(o.baokuanReal)} 爆款判级` },')),
    ("LiveMonitor 的分母又写死成 7", "§3", _sub(CONSOLE, "total={portsTotal}", "total={7}")),
    ("有 v7 也一直用旧灯", "§3", _sub(CONSOLE, "const livePorts = v7 ? v7Ports : legacyPorts;", "const livePorts = legacyPorts;")),
    ("新灯时不加经验卡", "§3", _sub(CONSOLE, '    ...(v7 ? [{ k: "经验卡", v: comma(o.cards) }] : []),\n', "")),
    ("陈旧和掉线同一个颜色", "§3", _sub(CONSOLE, "stale: OLIVE, down: CORAL", "stale: CORAL, down: CORAL")),
    ("/console 从 /board 引 tsFmt", "§3", _sub(CONSOLE, 'import LiveMonitor from "@/components/LiveMonitor";\n',
                                              'import LiveMonitor from "@/components/LiveMonitor";\nimport { tsFmt } from "@/app/board/page";\n')),
    # §4
    ("/board 接了 v7", "§4", _sub("dashboard/app/board/page.tsx", "const onlinePorts = ", "const deskLamp = pulse?.v7?.desk_state;\n  const onlinePorts = ")),
    ("LiveMonitor 认 desk_state", "§4", _sub("dashboard/components/LiveMonitor.tsx", "export type Port = {", "// desk_state\nexport type Port = {")),
    ("对外合成层动了 v7", "§4", _sub("dashboard/lib/public-board-adjustments.ts", "    ...pulse,\n", "    ...pulse,\n    v7: null,\n")),
    # §5
    ("SystemStatus.tsx 回来了", "§5", lambda f: {**f, SYSTEM_STATUS: "export default function SystemStatus() { return null; }\n"}),
    ("/console 读 aw_n", "§5", _sub(CONSOLE, "  const portsTotal = ", "  const awN = (pulse as any)?.aw_n;\n  const portsTotal = ")),
    # §6
    ("README Step 0b 没列 v7", "§6", _sub(README, "#   - schemas/dashboard_views_v7_pulse_desk.sql", "#   - (v7 没列)")),
    ("verify #113 少数一列", "§6", _sub(VERIFY, "'sync_run_state', 'snaps_state')$q$", "'sync_run_state')$q$")),
    ("verify #113 期望写成 5", "§6", lambda f: {**f, VERIFY: re.sub(r"(SELECT '113',.*?\n\s*)'6',", r"\1'5',", f[VERIFY], count=1, flags=re.S)}),
    ("check_verify_rows_pg 底数里没有 #113", "§6", _sub(VERIFY_PG, '("112", "0"), ("113", "6")', '("112", "0")')),
    ("sql job 只跑一遍 v7、不跑夹具后半", "§6", _sub(CI, " -f schemas/dashboard_views_v7_pulse_desk.sql -f scripts/check_dash_pulse_v7.sql",
                                                 " -f scripts/check_dash_pulse_v7_setup.sql")),
    ("sql job 那一步挪到工作台之后", "§6", lambda f: {**f, CI: _move_ci_after_workbench(f[CI])}),
    ("sql job 那一步加 continue-on-error", "§6", _sub(CI, "\n        run: psql -v ON_ERROR_STOP=1 -q -f scripts/check_dash_pulse_v7_setup.sql",
                                                    "\n        continue-on-error: true\n        run: psql -v ON_ERROR_STOP=1 -q -f scripts/check_dash_pulse_v7_setup.sql")),
    ("python job 那一步加 if: false", "§6", _sub(CI, "\n        working-directory: scripts\n        run: python check_console_pulse.py",
                                                "\n        if: false\n        working-directory: scripts\n        run: python check_console_pulse.py")),
    ("python job 那一步删了", "§6", lambda f: {**f, CI: re.sub(r"\n      - name: \"看板写作台灯[^\n]*\n        working-directory: scripts\n"
                                                              r"        run: python check_console_pulse\.py\n", "\n", f[CI], count=1)}),
]


def _readback_before_commit(v7: str) -> str:
    rb = "\nselect desk_lineage_n, desk_state, sync_run_state, snaps_state from public.v_dash_system_pulse;\n"
    assert v7.count(rb) == 1 and v7.count("\ncommit;\n") == 1
    return v7.replace(rb, "\n", 1).replace("\ncommit;\n", rb + "\ncommit;\n", 1)


def _move_ci_after_workbench(ci: str) -> str:
    step = re.search(r"\n      - name: 看板脉搏 v7[^\n]*\n        run: psql[^\n]*\n", ci).group(0)
    ci = ci.replace(step, "\n", 1)
    i = ci.find("\n      - name: owner SQL v1_31")
    return ci[:i] + step.rstrip("\n") + ci[i:]


def selftest(files: dict[str, str]) -> int:
    base = check(files)
    if base:
        print("❌ selftest: 本仓本身就不过, 先修本仓:\n  " + "\n  ".join(base))
        return 1
    bad = 0
    for name, sec, mut in MUTATIONS:
        got = check(mut(files))
        if not any(x.startswith(sec) for x in got):
            print(f"  ❌ 反证没红: {name} (期望 {sec}, 实际 {got})")
            bad += 1
    if bad:
        return 1
    print(f"  ✓ 反证 {len(MUTATIONS)} 条都红在对的那一节 (§1–§6)")
    return 0


def main() -> int:
    files = load()
    if "--selftest" in sys.argv[1:]:
        return selftest(files)
    fails = check(files)
    for f in fails:
        print("  ❌", f)
    if fails:
        print(f"❌ /console 写作台灯 / 端口在线: {len(fails)} 条不过")
        return 1
    print("  ✓ §1 v7 前 18 列同 v5、后 6 列对、只 CREATE OR REPLACE、回读在 COMMIT 之后 · §2 看键建 v7、认不出的状态当 none · "
          "§3 旧灯原样 (6 端口、x/7)、新灯只数 3 个心跳、各端口显示自己的时间 · §4 对外页面不动 · §5 死灯删了 · "
          "§6 Step 0b / verify #113 / CI 接上了")
    return selftest(files)   # 反证每次都跑 (CI 只调一行)


if __name__ == "__main__":
    sys.exit(main())
