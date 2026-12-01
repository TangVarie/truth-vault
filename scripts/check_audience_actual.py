#!/usr/bin/env python3
"""批 4 ⑩ (D-169 ⑦): 「观众分析」解析不出留原文、ANSHEN / BJS1 走同一个解析、B 族空跑只读、audience_inferred_at 的守卫。

断行为不断源码 (D-051): §1–§5a/b 真的调解析函数、transform_row、空跑脚本、write_essence_back; §4e 跑脚本那一步的 run 也真交给
bash 跑 (脚本换成桩); 只有 §4e 的 workflow 形状、§5c/§5d (清单和 owner SQL 的文字) 读原文。所有格子都是合成的, 不碰库、不联网。

  §1 解析函数本身 (_common.parse_audience_analysis, 以前一条测试都没有): WTG 那种文本出确切的分数 (96% → 0.96, 性别键
     female / male)、阅读时长、data_source、_raw; 富文本 list 和拼起来的字符串结果一样; 只剩模板 / 「无」/ 空串 / None → None。
  §2 transform_row (真的 A 族 mapping, OKMAN_phase1): 解析得出 → actual_audience_data + audience_actual_synced_at, raw_extra 里
     没有 _audience_raw; 解析不出的非空格子 (「性别分布：男性居多」, 和核心列消失那条 CI 用例同一句) → 没有 actual_audience_data,
     raw_extra._audience_raw 正好是这一句; 富文本解析不出 → 存拼好的字符串 (不是 list); 只剩模板也留; 空串 / 空白 → 什么键都不写。
  §3 ANSHEN_phase1 / BJS_phase1 (真 mapping): 观众分析 → _audience_raw, 不在 raw_extra 单子上; 带 % 的格子解析得出, 模板格子进
     raw_extra._audience_raw、绝不出现 raw_extra['观众分析']。还在把观众分析按原列名放进 raw_extra 的 mapping 正好是 B 族 5 张
     (飞书表连不上, 冻着); 名字以 _ 开头的 (_template) 不算。映了观众分析的都映 _audience_raw。onboarder 的说明和 _template 也改成一律映。
  §4 B 族空跑脚本 (scripts/audience_parse_dryrun.py): a 输出是全 ASCII 的 JSON、叶子只有整数 (外加 tool / generated_at), 合成格子里的
     哨兵字、note_id 一个都不出来; 读库失败只出异常的类名、退出码 3; 参数不对退出码 2。b 用的就是 _common 那一个解析函数。c 客户端
     包了只读的一层, 写库的方法一调就抛; 源码里没有 .insert / .update / .upsert / .delete / .rpc 调用。d 合成格子上逐项计数对得上;
     缺省项目 = B 族 5 个。e workflow (.github/workflows/audience-dryrun.yml): on 只有 workflow_dispatch、没有输入; 只从 main 跑;
     service_role 只在跑脚本那一步的 env 出现一次; 那一步 shell: bash; stderr 进临时文件不打出来; 先查是这个脚本的 ASCII 报告才打;
     run 里没有 ${{ inputs. / github.event; 收尾删临时文件 (if: always()); 只读仓库权限。行为: 那一步的 run 原样交给
     bash --noprofile --norc -eo pipefail (和 Actions 一样) 跑, 脚本换成桩, 喂 §4a 里脚本真打出来的几种输出 (退出码 0 / 3 / 2)
     和几种坏的 (崩了带半截哨兵、报告前多一行 ASCII 或非 ASCII、tool 不对、什么都没打): 退出码照传、退出 0 但输出不对 → 非 0、
     非 0 带 ::error::; 只有查过的报告进日志和 Summary; 桩的 stderr 和哨兵字一个都不出来。
  §5 audience_inferred_at (批 4 ⑩c): a 人群非空 → audience_inferred_at 和 essence_annotated_at 同一个值 (_iso_now 换成每次不同的计数器
     也一样); b 人群是 {} / 没给 → 键在、是 None; dry_run 不写; c 它在 _REQUIRED_COLUMNS['notes'] 里; d owner SQL v1_40 的文字:
     先拿 SHARE ROW EXCLUSIVE 锁、有 lock_timeout、触发器在同一个 DO 里关了又开、文件末尾那句回滚和备份表注释里那句一字不差、
     备份表名在登记册里、头里写了三段要避开的时间和锁的正确说法; ci.yml sql job 那一步把 v1_40 跑两遍、夹在两份夹具中间;
     verify #117 和回填用同一个「人群非空」。

反证 (改坏之后必须红; 本文件实跑前三条, 其余在 PR 说明里逐条记了实改实跑的结果):
  · _audience_text 用逗号连富文本段               → §1 富文本那条红 (本文件 §1 末尾实跑)
  · 空跑脚本另抄一份解析函数                      → §4b 红 (本文件 §4b 实跑)
  · workflow 那一步去掉最后那句 exit、退出 0 但输出不对时不改成 1、日志或 Summary 不查就打 → §4e 行为红 (本文件 §4e 末尾实跑)
  · parse_audience_analysis 的 /100.0 改掉        → §1 分数红;    去掉 _GENDER_KEY 映射 → §1 性别键红
  · sync 回到「解析不出什么都不存」               → §2 / §3 红;  解析成功也存 _audience_raw → §2 红
  · 不消费 _audience_raw (让 leftover 塞进去)     → §2 富文本那条红 (存成了 list);  去掉 if aud_text → §2 空白那条红
  · ANSHEN / BJS1 任一份 yaml 改回 raw_extra       → §3 红;  新 mapping 把观众分析只放 raw_extra → §3「正好 B 族 5 张」红
  · 空跑脚本打一行样例 / note_id                  → §4a 红;  加一个 update 调用 → §4c 红;  按有没有 % 数 parsed → §4d 红
  · workflow 加 schedule / push、env 挪到 job 级、去掉 shell: bash → §4e 红
  · write_essence_back 第二次调 _iso_now          → §5a 红;  丢掉这个键 → §5a 红;  不管人群空不空都盖戳 → §5b 红
  · _REQUIRED_COLUMNS 去掉它                      → §5c 红

跑法: cd scripts && python check_audience_actual.py   (CI 的 python job 一行调用)
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("FEISHU_APP_ID", "x")
os.environ.setdefault("FEISHU_APP_SECRET", "y")

import _common as c  # noqa: E402
import annotate_essence_pass as essence  # noqa: E402
import audience_parse_dryrun as dryrun  # noqa: E402
import sync_feishu_notes_to_truth_vault as engine  # noqa: E402

B5 = ("HXZ_FB", "HXZ_QD", "NRT_phase2", "NRT_phase3", "NUC_phase1")
WTG = "性别分布：男性4%，女性96%；年龄分布：<18占2%，18-24占5%，25-34占45%；城市分布：上海11%，北京5%；阅读时长：14.7秒"
WTG_RUNS = [{"text": "性别分布：男性4%，女"}, {"text": "性96%；年龄分布：<18占2%，18-24占5%，25-34占45%；城市分布："},
            "上海11%，北京5%；阅读时长：14.7秒"]
TEMPLATE = "性别分布：；年龄分布：；城市分布："
FAIL_TEXT = "性别分布：男性居多"            # ci.yml 核心列消失那条用例 (check_core_fields_absent.py) 用的同一句
SENTINEL = "哨兵句不许出现在输出里"


# ── §1 解析函数 ────────────────────────────────────────────────────────────────
def _parse_cases() -> None:
    got = c.parse_audience_analysis(WTG)
    want = {"gender_distribution": {"male": 0.04, "female": 0.96},
            "age_distribution": {"<18": 0.02, "18-24": 0.05, "25-34": 0.45},
            "city_distribution": {"上海": 0.11, "北京": 0.05},
            "read_duration_sec": 14.7, "data_source": "feishu_观众分析", "_raw": WTG}
    assert got == want, f"§1 WTG 文本解析结果不对:\n  {got}\n  应为 {want}"
    rich = c.parse_audience_analysis(WTG_RUNS)
    assert rich == got, f"§1 富文本 list (一段文本切成几段 run) 应和拼起来的字符串解析得一样:\n  {rich}"
    for empty in (TEMPLATE, "无", "", "   ", None, [], [{"text": ""}], "性别分布：无；年龄分布：无"):
        assert c.parse_audience_analysis(empty) is None, f"§1 {empty!r} 应解析成 None"


def check_parser() -> None:
    _parse_cases()
    # 反证: 富文本段用逗号连 (像 _direction_key 那样) → 「女」「性96%」被拆开, 性别段解析不出来
    real = c._audience_text
    comma = lambda v: ", ".join((x.get("text", "") if isinstance(x, dict) else str(x)) for x in v) \
        if isinstance(v, list) else real(v)                                   # noqa: E731
    with patch.object(c, "_audience_text", comma):
        try:
            _parse_cases()
        except AssertionError:
            pass
        else:
            raise AssertionError("§1 反证没变红: 富文本段用逗号连, §1 还是绿的")
    print("  §1 解析函数: WTG 文本出确切分数 / 性别键 / 阅读时长 / _raw; 富文本和字符串一样; 模板 / 无 / 空 → None; "
          "逗号连富文本就红 (反证) ✓")


# ── §2 transform_row (A 族 mapping) ───────────────────────────────────────────
def _row(mapping: dict, cell, rid: str = "r") -> tuple[dict, list]:
    base = {"笔记内容": "正文", "文案": "正文"}
    fields = dict(base) if cell is _ABSENT else {**base, "观众分析": cell}
    note, _, und = engine.transform_row(mapping, rid, fields)
    return note, und


_ABSENT = object()


def check_transform_a_family() -> None:
    m = c.load_mapping("OKMAN_phase1")
    assert m["field_mapping"].get("观众分析") == "_audience_raw", "§2 前提: OKMAN 映 _audience_raw"
    note, _ = _row(m, WTG)
    rx = note.get("raw_extra") or {}
    assert note.get("actual_audience_data") == c.parse_audience_analysis(WTG), f"§2 解析得出的进 actual_audience_data: {note.get('actual_audience_data')}"
    assert note.get("audience_actual_synced_at"), "§2 解析得出的要盖 audience_actual_synced_at"
    assert "_audience_raw" not in rx, "§2 解析得出的不另存 raw_extra._audience_raw (actual_audience_data._raw 里已经有原文)"
    for cell, want in ((FAIL_TEXT, FAIL_TEXT), (f"  {FAIL_TEXT}\n", FAIL_TEXT), (TEMPLATE, TEMPLATE),
                       ([{"text": "性别分布："}, {"text": "男性居多"}], FAIL_TEXT), (["性别分布：", "男性居多"], FAIL_TEXT)):
        note, _ = _row(m, cell)
        rx = note.get("raw_extra") or {}
        assert "actual_audience_data" not in note and "audience_actual_synced_at" not in note, f"§2 {cell!r} 解析不出, 不写解析列"
        assert rx.get("_audience_raw") == want, f"§2 {cell!r} 解析不出: raw_extra._audience_raw 应正好是 {want!r}, 实际 {rx.get('_audience_raw')!r}"
        assert "观众分析" not in rx
    for cell in ("", "   ", "\n\t", [], [{"text": ""}], _ABSENT):
        note, _ = _row(m, cell)
        rx = note.get("raw_extra") or {}
        assert "_audience_raw" not in rx and "actual_audience_data" not in note, f"§2 空格子 {cell!r} 什么键都不写: {sorted(rx)}"
    print("  §2 transform_row (OKMAN): 解析得出 → actual_audience_data、不另存原文; 解析不出的非空格子 (含富文本、只剩模板) → "
          "raw_extra._audience_raw 存归一后的字符串; 空格子什么都不写 ✓")


# ── §3 ANSHEN / BJS1 + 全部 mapping ───────────────────────────────────────────
def check_mappings() -> None:
    pct = "性别分布：女性70%，男性30%；年龄分布：25-34占60%"
    for pid in ("ANSHEN_phase1", "BJS_phase1"):
        m = c.load_mapping(pid)
        assert m["field_mapping"].get("观众分析") == "_audience_raw", f"§3 {pid}: 观众分析应映 _audience_raw"
        assert "观众分析" not in (m.get("project_specific_fields_to_raw_extra") or []), f"§3 {pid}: 观众分析不该再在 raw_extra 单子上"
        note, und = _row(m, pct)
        assert note.get("actual_audience_data", {}).get("gender_distribution") == {"female": 0.7, "male": 0.3}, \
            f"§3 {pid}: 带 % 的格子应解析得出: {note.get('actual_audience_data')}"
        note, und = _row(m, TEMPLATE)
        rx = note.get("raw_extra") or {}
        assert "观众分析" not in und and "观众分析" not in rx and "观众分析" not in (rx.get("_undeclared") or {}), \
            f"§3 {pid}: 不许再出现 raw_extra['观众分析'] / _undeclared: {sorted(rx)}"
        assert rx.get("_audience_raw") == TEMPLATE and "actual_audience_data" not in note, f"§3 {pid}: 模板格子留在 _audience_raw"
    raw_only, wrong_target = set(), []
    for f in sorted((ROOT / "mappings").glob("*.yaml")):
        if f.stem.startswith("_"):
            continue
        m = c.load_mapping(f.stem)
        if "观众分析" in (m.get("project_specific_fields_to_raw_extra") or []):
            raw_only.add(f.stem)
        t = (m.get("field_mapping") or {}).get("观众分析")
        if t is not None and t != "_audience_raw":
            wrong_target.append(f"{f.stem}→{t}")
    assert raw_only == set(B5), (f"§3 还把观众分析按原列名放进 raw_extra 的 mapping 应正好是 B 族 5 张 (飞书表连不上): "
                                 f"多了 {sorted(raw_only - set(B5))} 少了 {sorted(set(B5) - raw_only)}")
    assert not wrong_target, f"§3 观众分析只能映 _audience_raw: {wrong_target}"
    tpl = yaml.safe_load((ROOT / "mappings" / "_template.yaml").read_text(encoding="utf-8"))
    assert tpl["field_mapping"].get("观众分析") == "_audience_raw" and "观众分析" not in tpl["project_specific_fields_to_raw_extra"], \
        "§3 _template.yaml 也该一律映 _audience_raw"
    corpus = (ROOT / "onboarder" / "corpus.py").read_text(encoding="utf-8")
    assert "观众分析 → 一律映 _audience_raw" in corpus and "按【原列名「观众分析」】" not in corpus, \
        "§3 onboarder/corpus.py 的说明还在教「解析不出的按原列名进 raw_extra」"
    print(f"  §3 ANSHEN / BJS1 映 _audience_raw: 带 % 的解析得出、模板留原文、没有 raw_extra['观众分析']; "
          f"按原列名留 raw_extra 的正好是 B 族 {len(B5)} 张; _template / onboarder 说明一律映 ✓")


# ── §4 B 族空跑脚本 + workflow ────────────────────────────────────────────────
DRY_ROWS = {
    "HXZ_FB": [
        {"note_id": "n-sentinel-0001", "aud": WTG},                                          # 解析得出, 带 %
        {"note_id": "n-sentinel-0002", "aud": f"{SENTINEL}：女性60%，男性50%"},              # 带 %, 解析不出 (键不认)
        {"note_id": "n-sentinel-0003", "aud": "性别分布：女性60%，男性50%"},                 # 解析得出, 性别加起来 1.1
        {"note_id": "n-sentinel-0004", "aud": "性别分布：女性70，男性30"},                   # 只有数字没有 %, 解析得出
        {"note_id": "n-sentinel-0005", "aud": TEMPLATE},                                     # 只剩模板 (没有数字)
        {"note_id": "n-sentinel-0006", "aud": None},                                         # 空
        {"note_id": "n-sentinel-0007", "aud": "   "},                                        # 空白
    ],
    "NUC_phase1": [
        {"note_id": "n-sentinel-0101", "aud": WTG_RUNS},                                     # 富文本, 解析得出
        {"note_id": "n-sentinel-0102", "aud": "阅读时长：12秒"},                             # 只有阅读时长
        {"note_id": "n-sentinel-0103", "aud": "年龄分布：25-34占150%"},                      # 分数 > 1
        {"note_id": "n-sentinel-0104", "aud": f"性别分布：{SENTINEL}"},                      # 没有数字, 解析不出
        {"note_id": "n-sentinel-0105", "aud": "性别分布：女性60\uff05"},                      # 全角 ％: 解析不出
    ],
}
DRY_WANT = {
    "HXZ_FB": {"rows_raw": 5, "rows_pct": 3, "rows_fullwidth_pct": 0, "parsed": 3, "parsed_gender": 3, "parsed_age": 1,
               "parsed_city": 1, "parsed_read_only": 0, "parsed_no_pct": 1, "pct_not_parsed": 1, "template_only": 1,
               "gender_sum_off": 1, "frac_gt_1": 0, "parse_raised": 0},
    "NUC_phase1": {"rows_raw": 5, "rows_pct": 2, "rows_fullwidth_pct": 1, "parsed": 3, "parsed_gender": 1, "parsed_age": 2,
                   "parsed_city": 1, "parsed_read_only": 1, "parsed_no_pct": 1, "pct_not_parsed": 0, "template_only": 1,
                   "gender_sum_off": 0, "frac_gt_1": 1, "parse_raised": 0},
}


class _FakeQ:
    """够 _ReadOnly + fetch_all_pages 用的假查询; 写库的方法也有 (只读那一层要挡住它们, 不是靠这里没有)。"""

    def __init__(self, db: "_FakeSB"):
        self.db, self.pid, self._rng = db, None, None

    def select(self, cols):
        self.db.selects.append(cols)
        return self

    def eq(self, col, val):
        assert col == "project_id"
        self.pid = val
        return self

    def order(self, col):
        assert col == "note_id"
        return self

    def range(self, a, b):
        self._rng = (a, b)
        return self

    def execute(self):
        if self.db.boom:
            raise ConnectionError(f"boom {SENTINEL} n-sentinel-0001")
        rows = sorted(self.db.rows.get(self.pid, []), key=lambda r: r["note_id"])
        a, b = self._rng or (0, len(rows))
        return type("R", (), {"data": rows[a:b + 1]})()

    def insert(self, *a, **k): self.db.writes += 1; return self             # noqa: E704
    def update(self, *a, **k): self.db.writes += 1; return self             # noqa: E704
    def upsert(self, *a, **k): self.db.writes += 1; return self             # noqa: E704
    def delete(self, *a, **k): self.db.writes += 1; return self             # noqa: E704


class _FakeSB:
    def __init__(self, rows, boom=False):
        self.rows, self.boom, self.selects, self.writes = rows, boom, [], 0

    def schema(self, s):
        assert s == "truth_vault"
        return self

    def table(self, t):
        assert t == "notes"
        return _FakeQ(self)

    def rpc(self, *a, **k):
        self.writes += 1
        return self


def _run_dryrun(sb, argv=()) -> tuple[int, str]:
    out = io.StringIO()
    with patch.object(dryrun, "get_supabase_client", lambda: sb), contextlib.redirect_stdout(out):
        rc = dryrun.main(list(argv))
    return rc, out.getvalue()


def _leaves(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _leaves(v, f"{path}.{k}")
    else:
        yield path, obj


def check_dryrun() -> None:
    # a 输出隐私 + d 计数
    sb = _FakeSB(DRY_ROWS)
    rc, out = _run_dryrun(sb, ["--projects", "HXZ_FB,NUC_phase1"])
    assert rc == 0, f"§4a 退出码 {rc}"
    real = [(rc, out)]                  # 脚本真打出来的几种 (退出码, stdout), §4e 拿去喂 workflow 那一步
    assert out.isascii() and out.count("\n") == 1, f"§4a 输出应是一行全 ASCII: {out[:200]!r}"
    assert SENTINEL not in out and "n-sentinel" not in out and "性别" not in out
    rep = json.loads(out)
    assert set(rep) == {"tool", "generated_at", "projects", "totals"} and rep["tool"] == dryrun.TOOL
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?", rep["generated_at"]), rep["generated_at"]
    bad = [p for p, v in _leaves(rep) if p not in (".tool", ".generated_at") and not (isinstance(v, int) and not isinstance(v, bool))]
    assert not bad, f"§4a 除 tool / generated_at 外叶子只能是整数: {bad}"
    assert rep["projects"] == DRY_WANT, f"§4d 合成格子上的计数不对:\n  {rep['projects']}\n  应为 {DRY_WANT}"
    assert rep["totals"] == {k: DRY_WANT["HXZ_FB"][k] + DRY_WANT["NUC_phase1"][k] for k in dryrun.COUNTERS}, rep["totals"]
    assert sb.selects and all(s == "note_id, aud:raw_extra->观众分析" for s in sb.selects), f"§4 只取这两样: {sb.selects}"
    assert dryrun.B5 == B5, "§4d 缺省项目应是 B 族 5 个"
    rc, out = _run_dryrun(_FakeSB({}))
    assert rc == 0 and sorted(json.loads(out)["projects"]) == sorted(B5), f"§4d 不给 --projects 就跑 B 族 5 个: {out[:200]}"
    # 读库失败: 只出类名; 参数不对: 2
    rc, out = _run_dryrun(_FakeSB(DRY_ROWS, boom=True))
    real.append((rc, out))
    assert rc == 3 and json.loads(out) == {"tool": dryrun.TOOL, "status": "read_failed", "exc_type": "ConnectionError"}, out
    assert SENTINEL not in out and "sentinel" not in out
    for argv in (["--projects", "HXZ_FB;drop"], ["--projects", ""], ["--nope"]):
        with contextlib.redirect_stderr(io.StringIO()):
            rc, out = _run_dryrun(_FakeSB({}), argv)
        assert rc == 2, f"§4a 参数 {argv} 应退出 2, 实际 {rc}"
        real.append((rc, out))
    # b 同一个解析函数 (反证: 换成一份本地拷贝 → 红)
    assert dryrun.parse_audience_analysis is c.parse_audience_analysis, "§4b 空跑脚本另有一份解析函数"
    assert dryrun._audience_text is c._audience_text
    with patch.object(dryrun, "parse_audience_analysis", lambda v: c.parse_audience_analysis(v)):
        assert dryrun.parse_audience_analysis is not c.parse_audience_analysis, "§4b 反证没变红"
    # c 只读: 写库的方法一调就抛; 源码里没有写库调用
    ro = dryrun._ReadOnly(_FakeSB(DRY_ROWS))
    for verb in ("insert", "update", "upsert", "delete", "rpc"):
        for target in (ro, ro.schema("truth_vault").table("notes")):
            try:
                getattr(target, verb)
            except PermissionError:
                continue
            raise AssertionError(f"§4c 只读那一层放过了 {verb}")
    sb = _FakeSB(DRY_ROWS)
    dryrun.run(sb, ("HXZ_FB",))
    assert sb.writes == 0
    tree = ast.parse((HERE / "audience_parse_dryrun.py").read_text(encoding="utf-8"))
    calls = [n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr in ("insert", "update", "upsert", "delete", "rpc")]
    assert not calls, f"§4c 空跑脚本里不许有写库调用: {calls}"
    check_workflow(real)
    print("  §4 B 族空跑: 输出一行全 ASCII、只有整数 (哨兵字和 note_id 一个不出来), 读库失败只出类名 (3)、参数不对 (2); "
          "同一个解析函数; 只读那一层挡住 5 种写; 合成格子逐项计数对; workflow 形状对、那一步真跑: 退出码照传、没查过的一个字不打 (4 条反证都红) ✓")


def check_workflow(real: list[tuple[int, str]]) -> None:
    path = ROOT / ".github" / "workflows" / "audience-dryrun.yml"
    text = path.read_text(encoding="utf-8")
    wf = yaml.safe_load(text)
    on = wf.get("on", wf.get(True))
    assert isinstance(on, dict) and set(on) == {"workflow_dispatch"} and not on["workflow_dispatch"], \
        f"§4e 只能手动点、没有输入: {on}"
    assert wf.get("permissions") in (None, {"contents": "read"}) and "env" not in wf, "§4e workflow 级不许有 env / 宽权限"
    assert list(wf["jobs"]) == ["dryrun"]
    job = wf["jobs"]["dryrun"]
    assert job.get("if") == "github.ref == 'refs/heads/main'", f"§4e 只从 main 跑: {job.get('if')}"
    assert job.get("permissions") == {"contents": "read"} and "env" not in job, "§4e job 只读仓库、job 级不许有 env"
    assert int(job.get("timeout-minutes", 999)) <= 10
    assert text.count("secrets.SUPABASE_SERVICE_ROLE_KEY") == 1 and text.count("secrets.") == 2, "§4e 钥匙只出现在一处"
    steps = job["steps"]
    runner = [s for s in steps if "audience_parse_dryrun.py" in str(s.get("run") or "")]
    assert len(runner) == 1, "§4e 跑脚本的应正好一步"
    st = runner[0]
    assert set((st.get("env") or {})) == {"SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"}, f"§4e 两把钥匙只给这一步: {st.get('env')}"
    assert all(not s.get("env") for s in steps if s is not st), "§4e 别的步骤不许有 env"
    assert st.get("shell") == "bash", "§4e 跑脚本那一步要 shell: bash (Actions 用 bash -eo pipefail 跑它; 下面的行为测试也这么跑)"
    assert st.get("working-directory") == "scripts"
    run = st["run"]
    assert '> "$AD/report.json" 2> "$AD/stderr.txt"' in run and "stderr.txt" not in run.replace('2> "$AD/stderr.txt"', ""), \
        "§4e stdout / stderr 先进临时文件, stderr 不打出来"
    assert 'r.get("tool") == "audience-parse-dryrun"' in run and "t.isascii()" in run, "§4e 打之前先查是这个脚本的 ASCII 报告"
    assert run.index("ok=true") < run.index('cat "$AD/report.json"'), "§4e 查过才打"
    for s in steps:
        r = str(s.get("run") or "")
        assert "${{" not in r, f"§4e run 里不许拼表达式: {r[:80]}"
    assert "github.event" not in text.split("\njobs:")[1] and "inputs." not in text, "§4e 不读输入 / 事件内容"
    cleanup = steps[-1]
    assert cleanup.get("if") == "always()" and 'rm -rf "$RUNNER_TEMP/audience-dryrun"' in cleanup.get("run", ""), "§4e 收尾删临时文件"
    co = next(s for s in steps if str(s.get("uses", "")).startswith("actions/checkout@"))
    assert (co.get("with") or {}).get("persist-credentials") is False, "§4e checkout 不留凭证"
    # 行为: 那一步的 run 原样交给 bash 跑, 脚本换成桩 (脚本真打出来的几种 + 几种坏的输出)
    probs = _step_problems(run, real)
    assert not probs, "§4e 跑脚本那一步的行为不对:\n  " + "\n  ".join(probs)
    # 反证 (本文件实跑): 改坏那一步的四处, 行为测试必须红
    for name, old, new in (
        ("去掉最后那句 exit (脚本失败照样绿)", 'if [ "$rc" != 0 ]; then echo "::error::$HINT"; exit "$rc"; fi', ""),
        ("退出 0 但输出不对时不改成 1", '\n  rc=1\n', "\n"),
        ("日志里不查就打", 'if [ "$ok" = true ]; then cat "$AD/report.json"; fi', 'cat "$AD/report.json"'),
        ("Summary 里不查就打", """if [ "$ok" = true ]; then echo '```json'; cat "$AD/report.json"; echo '```'; fi""",
         """echo '```json'; cat "$AD/report.json"; echo '```'"""),
    ):
        assert run.count(old) == 1, f"§4e 反证「{name}」的锚点没找到: workflow 改了这几行, 就把这里的反证一起改"
        assert _step_problems(run.replace(old, new), real, first_only=True), f"§4e 反证没变红: {name}"


_STUB = "import sys\nsys.stdout.buffer.write({out!r})\nsys.stderr.buffer.write({err!r})\nsys.exit({rc})\n"
_STUB_ERR = f"Traceback (most recent call last): {SENTINEL} n-sentinel-0003\n".encode()


def _run_step(run: str, out: bytes, rc: int) -> tuple[int, str, str]:
    """把跑脚本那一步的 run 原样交给 bash (和 Actions 的 shell: bash 一样: --noprofile --norc -eo pipefail {0}),
    工作目录里的 audience_parse_dryrun.py 换成桩: 打给定的 stdout、一句带哨兵的 stderr、按给定的退出码退。
    python 用跑这个守卫的那个解释器 (那一步里查报告的 python -c 是真跑的)。返回 (那一步的退出码, 日志, Summary)。"""
    bash = shutil.which("bash")
    assert bash, "§4e 要有 bash 才能跑那一步"
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        wd, bindir, rt = t / "scripts", t / "bin", t / "runner_temp"
        for d in (wd, bindir, rt):
            d.mkdir()
        (wd / "audience_parse_dryrun.py").write_text(_STUB.format(out=out, err=_STUB_ERR, rc=rc), encoding="utf-8")
        py = bindir / "python"
        py.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} \"$@\"\n", encoding="utf-8")
        py.chmod(0o755)
        summary = t / "summary.md"
        summary.write_text("", encoding="utf-8")
        body = t / "step.sh"
        body.write_text(run, encoding="utf-8")
        env = {"PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}", "RUNNER_TEMP": str(rt),
               "GITHUB_STEP_SUMMARY": str(summary), "SUPABASE_URL": "x", "SUPABASE_SERVICE_ROLE_KEY": "x",
               "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
        p = subprocess.run([bash, "--noprofile", "--norc", "-eo", "pipefail", str(body)], cwd=wd, env=env,
                           capture_output=True, timeout=60)
        return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace"), summary.read_text(encoding="utf-8")


def _step_problems(run: str, real: list[tuple[int, str]], first_only: bool = False) -> list[str]:
    """各种退出码 × 各种 stdout 下那一步该怎样: 退出码照传 (退出 0 但输出不对 → 非 0), 非 0 带 ::error::;
    只有查过是这个脚本的全 ASCII 报告才进日志和 Summary; 桩的 stderr 和哨兵字一个都不出来。返回不对的地方。"""
    leak = f"{SENTINEL} n-sentinel-0001".encode()
    rep = next(o for r, o in real if r == 0).encode()
    cases: list[tuple[str, bytes, int, int | None, bool]] = [
        # (说明, 桩的 stdout, 桩的退出码, 那一步应有的退出码 (None = 非 0 就行), 报告该不该打出来)
        *((f"脚本真打的 (退出码 {r})", o.encode(), r, r, bool(o.strip())) for r, o in real),
        ("崩了, stdout 里半截带哨兵", leak + b"\n", 1, 1, False),
        ("退出码 3、stdout 不是报告", b"n-sentinel-0002\n", 3, 3, False),
        ("退出 0、报告前多一行非 ASCII", leak + b"\n" + rep, 0, None, False),
        ("退出 0、报告前多一行 ASCII (库打的)", b"n-sentinel-0002 debug\n" + rep, 0, None, False),
        ("退出 0、ASCII JSON 但 tool 不对", json.dumps({"tool": "x", "k": "n-sentinel-0002"}).encode() + b"\n", 0, None, False),
        ("退出 0、什么都没打", b"", 0, None, False),
    ]
    probs: list[str] = []
    for what, out, rc, want, shown in cases:
        got, log, summ = _run_step(run, out, rc)
        bad = []
        if (got != want) if want is not None else got == 0:
            bad.append(f"退出码 {got} (应为 {want if want is not None else '非 0'})")
        if (got != 0) != ("::error::" in log):
            bad.append("退出码和 ::error:: 对不上")
        if "sentinel" in log + summ or SENTINEL in log + summ:
            bad.append("哨兵字 / stderr 进了日志或 Summary")
        line = out.decode("ascii", "replace").strip()
        if shown and not (line in log and f"```json\n{line}\n```" in summ):
            bad.append("查过的报告没进日志和 Summary")
        if not shown and ('"tool"' in log or "```json" in summ):
            bad.append("没查过的输出进了日志或 Summary")
        if bad:
            probs.append(f"{what}: {'; '.join(bad)}")
            if first_only:
                return probs
    return probs


# ── §5 audience_inferred_at ───────────────────────────────────────────────────
class _SB:
    def __init__(self):
        self.writes: list[dict] = []

    def schema(self, *_): return self                                       # noqa: E704
    def table(self, *_): return self                                        # noqa: E704
    def eq(self, *_): return self                                           # noqa: E704
    def execute(self): return None                                          # noqa: E704

    def update(self, payload):
        self.writes.append(dict(payload))
        return self


ESSENCE = {"emotional_lever": "好奇驱动", "emotional_valence": "neutral", "emotional_intensity": "low",
           "human_truth_archetype": None, "trend_dependencies": [], "content_format": None}


def _write(audience, dry_run=False, omit=False) -> list[dict]:
    n = iter(range(1000))
    sb = _SB()
    parsed = {"essence": dict(ESSENCE)} if omit else {"essence": dict(ESSENCE), "audience": audience}
    with patch.object(essence, "_iso_now", lambda: f"2026-12-08T00:00:{next(n):02d}"):
        essence.write_essence_back(sb, "P_x", "m", parsed, None, dry_run=dry_run)
    return sb.writes


def check_essence() -> None:
    w = _write({"demographic": {"gender_skew": "female"}})
    assert len(w) == 1 and "audience_inferred_at" in w[0], f"§5a 人群非空要写 audience_inferred_at: {w}"
    assert w[0]["audience_inferred_at"] == w[0]["essence_annotated_at"] is not None, \
        f"§5a audience_inferred_at 要和 essence_annotated_at 同一个值 (同一次 _iso_now): {w[0].get('audience_inferred_at')} / {w[0].get('essence_annotated_at')}"
    for aud, omit in (({}, False), (None, False), (None, True)):
        w = _write(aud, omit=omit)
        assert "audience_inferred_at" in w[0] and w[0]["audience_inferred_at"] is None and w[0]["essence_annotated_at"], \
            f"§5b 人群是空的 ({aud!r}, omit={omit}) → 键在、值 None: {w[0].get('audience_inferred_at', '缺键')!r}"
        assert w[0]["inferred_audience_profile"] == {}
    assert _write({"a": 1}, dry_run=True) == [], "§5b dry_run 不写"
    assert "audience_inferred_at" in c._REQUIRED_COLUMNS["notes"], "§5c audience_inferred_at 要在 _REQUIRED_COLUMNS['notes'] 里"
    assert "audience_inferred_at" in c._KNOWN_NOTE_COLUMNS
    check_owner_sql()
    print("  §5 audience_inferred_at: 人群非空和 essence_annotated_at 同一刻、空的写 None、dry_run 不写、进了 _REQUIRED_COLUMNS; "
          "v1_40 先拿锁 / 触发器关了又开 / 回滚句和表注释一致 / 备份已登记 / CI 跑两遍; #117 和回填同一个「人群非空」 ✓")


V140 = "notes_v1_40_audience_inferred_at_backfill.sql"
BACKUP = "backup_notes_audience_inferred_at_20261208"
NONEMPTY = "inferred_audience_profile IS NOT NULL AND inferred_audience_profile <> '{}'::jsonb"


def check_owner_sql() -> None:
    sql = (ROOT / "schemas" / V140).read_text(encoding="utf-8")
    body = "\n".join(ln for ln in sql.splitlines() if not ln.lstrip().startswith("--"))
    flat = " ".join(body.split())
    head = sql.split("\nBEGIN;")[0]
    # 先拿锁, 锁的说法对
    assert flat.index("BEGIN;") < flat.index("SET LOCAL lock_timeout") < flat.index(
        "LOCK TABLE truth_vault.notes IN SHARE ROW EXCLUSIVE MODE;") < flat.index("CREATE TEMP TABLE _v140"), "§5d 先拿锁再取要填的篇"
    assert "SHARE ROW EXCLUSIVE" in head and "ACCESS EXCLUSIVE" not in sql, "§5d 锁的说法: DISABLE TRIGGER 拿 SHARE ROW EXCLUSIVE (挡写不挡读)"
    for w in ("daily-sync", "features-sync", "tv-sync", "14:00 UTC"):
        assert w in head, f"§5d 文件头没写要避开的 {w}"
    # 触发器在同一个 DO 里关了又开
    do = re.search(r"DO \$fill\$(.*?)\$fill\$;", body, re.S)
    assert do, "§5d 找不到回填那个 DO 块"
    seq = re.findall(r"(DISABLE|ENABLE) TRIGGER (\w+)", do.group(1))
    assert seq == [("DISABLE", "tv_audit_notes"), ("DISABLE", "tv_notes_updated_at"),
                   ("ENABLE", "tv_notes_updated_at"), ("ENABLE", "tv_audit_notes")], f"§5d 触发器关 / 开: {seq}"
    assert "UPDATE truth_vault.notes" in do.group(1) and flat.count("DISABLE TRIGGER") == 2
    assert NONEMPTY in " ".join(body.split("CREATE TEMP TABLE _v140")[1].split(";")[0].split()), "§5d 回填的「人群非空」"
    # 回滚: 文件末尾那句 = 表注释里那句
    m = re.search(r"COMMENT ON TABLE truth_vault\." + BACKUP + r" IS\s*((?:'(?:[^']|'')*'\s*)+);", body)
    assert m, "§5d 找不到备份表的 COMMENT"
    comment = "".join(re.findall(r"'((?:[^']|'')*)'", m.group(1))).replace("''", "'")
    in_comment = re.search(r"(UPDATE truth_vault\.notes .*?;)", comment).group(1)
    tail = [ln[3:] for ln in sql.splitlines() if ln.startswith("-- UPDATE truth_vault.notes ")]
    assert tail == [in_comment], f"§5d 文件末尾的回滚句和表注释里的不一样:\n  {tail}\n  {in_comment}"
    assert "n.audience_inferred_at IS NOT DISTINCT FROM b.filled_with" in in_comment, "§5d 回滚只撤这份文件填的、之后没改过的"
    # 备份表登记了 (#92 和登记册一致由 check_verify_backup_registry.py 管)
    reg = (ROOT / "docs" / "backup-registry.md").read_text(encoding="utf-8")
    pats = [p.replace("\\|", "|") for p in re.findall(r"^\|\s*`(\^.*?\$)`", reg, re.M)]
    assert any(re.fullmatch(p, f"truth_vault.{BACKUP}") for p in pats), "§5d 备份表没登记在 docs/backup-registry.md"
    # ci.yml sql job: 夹具前半 → v1_40 → 中间一读 → v1_40 → 后半, 同一个 psql 会话
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    runs = [str(s.get("run") or "") for s in ci["jobs"]["sql"]["steps"] if V140 in str(s.get("run") or "")]
    assert len(runs) == 1, f"§5d ci.yml sql job 里应有一步跑 v1_40: {len(runs)}"
    files = re.findall(r"-f (\S+)", runs[0])
    assert files == ["scripts/check_audience_inferred_at_backfill_setup.sql", f"schemas/{V140}",
                     "scripts/check_audience_inferred_at_backfill.sql", f"schemas/{V140}",
                     "scripts/check_audience_inferred_at_backfill.sql"] and runs[0].count("psql ") == 1, f"§5d CI 那一步: {files}"
    # verify #117 和回填同一个「人群非空」
    ver = (HERE / "verify_supabase_state.sql").read_text(encoding="utf-8")
    r117 = re.search(r"SELECT '117',.*?(?=\nUNION ALL\n|\n\)\nSELECT\n)", ver, re.S)
    assert r117 and NONEMPTY in " ".join(r117.group(0).split()) and "IS DISTINCT FROM essence_annotated_at" in r117.group(0), \
        "§5d verify #117 应按同一个「人群非空」数, 且查和 essence 时间不同一刻的"


def main() -> int:
    check_parser()
    check_transform_a_family()
    check_mappings()
    check_dryrun()
    check_essence()
    print("\ncheck_audience_actual: §1–§5 全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
