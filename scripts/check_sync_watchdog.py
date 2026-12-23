#!/usr/bin/env python3
"""看门狗自检 (D-073): 把 sync-watchdog.yml 里那段 python 原样抠出来, 喂各种假 API 响应, 看判得对不对。

从 ci.yml 的内联块挪出来(2026-10-19, TV#202): ci.yml 体积闸 G6 到顶了, 规矩是新守卫写成 scripts/ 里的脚本。
在仓根跑: python scripts/check_sync_watchdog.py
"""
import os, pathlib
os.chdir(pathlib.Path(__file__).resolve().parent.parent)   # 下面的相对路径都按仓根
# 看门狗是"没人天天看 Actions"的最后一道; 它自己判错了比没有更坏 ——
# 报绿会让人以为夜跑好着, 而那正是 run #177 丢三步时日志给人的印象。
# 这里把它那段 python 原样抠出来, 喂四种假 API 响应, 看判得对不对。
# 反证: 把 conclusion=="success" 那个判据删掉 → 情形②(全失败)会变成绿, 本步红。
import io, contextlib, json, pathlib, re, textwrap, datetime as dt, yaml

wf = yaml.safe_load(pathlib.Path(".github/workflows/sync-watchdog.yml").read_text(encoding="utf-8"))
steps = [s for s in wf["jobs"]["watch"]["steps"] if s.get("run")]
body = next(s["run"] for s in steps if "WATCHED" in s["run"])
m = re.search(r"python - <<'PY'\n(.*?)\n\s*PY\s*$", body, re.S)
assert m, "抠不出看门狗那段 python —— 改了写法就同步改这条守卫"
src = textwrap.dedent(m.group(1))

def now(h=0):
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
def run_with(responses, error=None, code_src=None, states=None):
    """responses: {workflow 文件名: [run dict, ...]}; error 非空则让 API 抛它。
    code_src 不给就跑原样那段。返回 (exit_code, 输出)"""
    class FakeResp:
        def __init__(self, payload): self.payload = payload
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps(self.payload).encode()
    def fake_urlopen(req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        jm = re.search(r"/actions/runs/(\d+)/jobs", url)
        if jm:                                              # D-198: 某一趟的 job (看入库那一步跑没跑)
            if isinstance(error, dict) and "jobs" in error:
                raise RuntimeError(error["jobs"])
            run = next(r for rs in responses.values() for r in rs if str(r["id"]) == jm.group(1))
            return FakeResp({"jobs": INGESTED if run["_jobs"] is None else run["_jobs"]})
        name = url.split("/workflows/")[1].split("/runs")[0]
        # error 可以是 str(所有都报错) 或 {workflow: 消息}(只打指定的那个)。
        # 上一版只支持"所有都报错", 于是【一个验成了 + 另一个 403】这种最要紧的
        # 组合从没被测到 —— 而那正是 verified==0 兜底【盖不住】403 分支的场合。
        if isinstance(error, dict) and name in error:
            raise RuntimeError(error[name])
        if isinstance(error, str) and error:
            raise RuntimeError(error)
        if "/runs" not in url:                              # actions/workflows/<文件名>: 问这个 workflow 现在的状态
            st = (states or {}).get(name, "active")
            if isinstance(st, Exception):
                raise st
            return FakeResp({"state": st})
        if name not in responses:
            raise RuntimeError("HTTP Error 404: Not Found")
        ev = re.search(r"[?&]event=(\w+)", url)            # 和 GitHub 一样按 event 过滤
        return FakeResp({"workflow_runs": [r for r in responses[name] if not ev or r["event"] == ev.group(1)]})
    import urllib.request as ur
    ns = {"__name__": "__main__"}
    buf = io.StringIO(); code = 0
    real = ur.urlopen; ur.urlopen = fake_urlopen
    import os
    old = dict(os.environ)
    os.environ.update(REPO="o/r", GH_TOKEN="x", RUN_URL="http://run")
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile(code_src or src, "watchdog", "exec"), ns)
    except SystemExit as e:
        code = e.code or 0
    finally:
        ur.urlopen = real
        os.environ.clear(); os.environ.update(old)
    return code, buf.getvalue()

_ids = iter(range(1000, 10 ** 6))
def mkrun(hours_ago, conclusion, status="completed", event="schedule", title="Daily TV sync", jobs=None):
    """jobs=None: 入库那一步跑了 (INGESTED)。event="nightly": tv-worker 派的那一趟 (D-198)。"""
    if event == "nightly":
        event, title = "workflow_dispatch", title + ng.NIGHTLY_SUFFIX
    return {"id": next(_ids), "event": event, "display_title": title, "created_at": now(hours_ago),
            "run_started_at": now(hours_ago), "conclusion": conclusion,
            "status": status, "html_url": "http://x", "_jobs": jobs}
import sys
sys.path.insert(0, "scripts")
import nightly_gate as ng
INGESTED = [{"steps": [{"name": s, "conclusion": "success"} for s in ng.INGEST_STEP.values()]}]
NO_OP = [{"name": "gate", "steps": [{"name": "这一趟要不要真跑 (S-26 / D-198)", "conclusion": "success"}]},
         {"name": "sync", "conclusion": "skipped", "steps": []}]            # 闸说不跑的那一趟: 整趟绿、入库那一步没有
NEVER_RAN = [{"steps": []}]
BOTH = ["daily-sync.yml", "features-sync.yml"]

# ① 两趟都有近期成功 → 绿
code, out = run_with({w: [mkrun(5, "success")] for w in BOTH})
assert code == 0, f"① 都成功该绿, 实际 {code}: {out}"
assert "✅" in out, out

# ② 近期跑了但【一趟都没成功】(run #177 那种 cancelled 也在内) → 红
code, out = run_with({"daily-sync.yml": [mkrun(5, "cancelled"), mkrun(29, "success")],
                      "features-sync.yml": [mkrun(5, "success")]})
assert code == 1, f"② 全失败/取消该红, 实际 {code}: {out}"
assert "没有一趟成功" in out, out

# ③ 窗口内【一趟都没有】(cron 没触发 / 被 GitHub 停了) → 红
code, out = run_with({"daily-sync.yml": [mkrun(72, "success")],
                      "features-sync.yml": [mkrun(5, "success")]})
assert code == 1, f"③ cron 没触发该红, 实际 {code}: {out}"
assert "一趟 schedule 都没有" in out, out

# ④ 【从来没跑过】(刚合并的新 workflow) → 不该红, 但要说一声
code, out = run_with({"daily-sync.yml": [mkrun(5, "success")],
                      "features-sync.yml": []})
assert code == 0, f"④ 新 workflow 还没跑过不该红, 实际 {code}: {out}"
assert "还没有过任何 schedule 跑" in out, out

# ⑤ API 查不动(403 改权限 / 502)【不许】读成绿 —— 代班 review on #144 抓到的:
#    原来一个 except Exception 全吞成 note, 于是"一个 workflow 都没验过"会打勾。
# 404(还没进默认分支)是良性的 —— 但只有在【别的 workflow 真查成了】的前提下才放行,
# 否则就落进下面 ⑦ 那条("一个都没真查成")。两者的分界正是这条守卫要钉的。
code, out = run_with({"daily-sync.yml": [mkrun(5, "success")]})   # features 走 404
assert code == 0 and "还没进默认分支" in out, f"404 该放行并说明: {code} {out}"
# 非 404 的错误(403 改权限 / 502)必须判红
code, out = run_with({"daily-sync.yml": [mkrun(5, "success")]},
                     error="HTTP Error 403: Forbidden")
assert code == 1, f"⑤ API 查不动该判红(查不成 ≠ 没问题), 实际 {code}: {out}"
# ⚠️ 判据要钉在【只有这条分支才会打的那句话】上。第一版写的是 `"查不动" in out`,
#    而下面 ⑦ 那条兜底消息里也有"查不动"三个字 —— 于是把 403 误判成良性 404 时,
#    ⑦ 仍然让整体判红、out 里仍然有"查不动", 断言照样过。本 PR 通篇在修
#    "只查字符串在不在", 结果我在断言里又犯一次。改成钉那句独有的话。
assert "看门狗这一趟对它是瞎的" in out, f"403 该走【查不动】那条分支, 实际: {out}"
assert "还没进默认分支" not in out, f"403 不是 404, 不该按良性跳过: {out}"

# ⑥ 还在跑的(conclusion=null)【不许】判成失败 —— cron 漂移 5.5-6.3h + 180min 超时,
#    features-sync 完全可能在看门狗那一刻还没跑完。误报几次之后就没人看这些邮件了。
code, out = run_with({"daily-sync.yml": [mkrun(5, "success")],
                      "features-sync.yml": [mkrun(2, None, status="in_progress")]})
assert code == 0, f"⑥ 还在跑的不该判红, 实际 {code}: {out}"
assert "还在跑" in out, out

# ⑦ 全是"跳过"时不许打勾: 一个都没真查成 = 看门狗等于没跑
code, out = run_with({"daily-sync.yml": [], "features-sync.yml": []})
assert code == 1, f"⑦ 一个都没验成该判红, 实际 {code}: {out}"
assert "一个 workflow 都没真查成" in out, out

# ⑧ 窗口里【同时有"还在跑"和"失败"】: 上一版先判 running 就 continue, 于是那趟失败
#    被整个吞掉、还打勾(代班 review on #145)。失败必须照报。
code, out = run_with({"daily-sync.yml": [mkrun(5, "success")],
                      "features-sync.yml": [mkrun(1, None, status="in_progress"),
                                            mkrun(4, "failure")]})
assert code == 1, f"⑧ 窗口里有失败就该报, 不该被'还在跑'吞掉, 实际 {code}: {out}"
assert "没有一趟成功" in out, out

# ⑨ status 是 pending(不在任何白名单里)也得当"还没跑完", 不许报成失败。
#    判据钉 conclusion is None 才对这个枚举封闭。
code, out = run_with({"daily-sync.yml": [mkrun(5, "success")],
                      "features-sync.yml": [mkrun(1, None, status="pending")]})
assert code == 0, f"⑨ pending 也是没跑完, 不该判红, 实际 {code}: {out}"
assert "还在跑" in out, out

# ⑩ "一个验成了 + 另一个 403": verified==0 那条兜底【盖不住】这种, 403 分支必须自己判红。
code, out = run_with({"daily-sync.yml": [mkrun(5, "success")]},
                     error={"features-sync.yml": "HTTP Error 403: Forbidden"})
assert code == 1, f"⑩ 有一个验成了也不能放过另一个 403, 实际 {code}: {out}"
assert "看门狗这一趟对它是瞎的" in out, out
assert "一个 workflow 都没真查成" not in out, f"⑩ 这次该是 403 分支判的红, 不是兜底: {out}"

# ⑪ 只有"还在跑"的那些不算验过 —— 否则兜底会被它们撑起来而失效。
#    两种"跳过"各测一次: 【从来没跑过】(responses 里是空 list)和【404 还没进默认
#    分支】(responses 里根本没这个 key)。上一版只写了前者, 注释却标着"404 跳过" ——
#    于是 404 那一支要是哪天开始计入 verified, 这条根本发现不了(代班 review on #146)。
code, out = run_with({"daily-sync.yml": [],            # 从来没跑过
                      "features-sync.yml": [mkrun(1, None, status="in_progress")]})
assert code == 1, f"⑪a 没跑过+还在跑 = 一个都没真查成, 该判红, 实际 {code}: {out}"
assert "一个 workflow 都没真查成" in out, out
code, out = run_with({                                  # daily-sync 不在 responses → 404
                      "features-sync.yml": [mkrun(1, None, status="in_progress")]})
assert code == 1, f"⑪b 404跳过+还在跑 也该判红, 实际 {code}: {out}"
assert "一个 workflow 都没真查成" in out, out
assert "还没进默认分支" in out, f"⑪b 该走 404 那一支: {out}"

# ⑫ 季度那趟【过了第一趟该跑的日子还从来没跑过】→ 红; 日子没到 → 只是说明。
#    不钉这条, 季度 cron 一次都没触发时 ④ 那条"新上线放行"会一直放行(Codex on #202)。
both_ok = {w: [mkrun(5, "success")] for w in BOTH}
# 两头都把日子改写掉, 不靠真钟: 不然 2027-01-04 之后 ⑫a 自己就红了(codex review on TV#202)
due_src = src.replace('"2027-01-04"', '"2000-01-01"')
assert due_src != src, "WATCHED 里季度那条的第一趟日子改了 —— 同步改这条守卫"
code, out = run_with({**both_ok, "feature-discovery.yml": []}, code_src=src.replace('"2027-01-04"', '"2999-01-01"'))
assert code == 0 and "还没有过任何 schedule 跑" in out, f"⑫a 第一趟日子没到该放行: {code} {out}"
code, out = run_with({**both_ok, "feature-discovery.yml": []}, code_src=due_src)
assert code == 1 and "该跑过第一趟了" in out, f"⑫b 过了日子还没跑过该红: {code} {out}"
code, out = run_with({**both_ok, "feature-discovery.yml": [mkrun(24 * 30, "success")]},
                     code_src=due_src)
assert code == 0, f"⑫c 季度窗口(93 天)里有一趟成功就该绿: {code} {out}"

# ⑬ 首图那一趟 (D-158) 文档写的停法是在 Actions 里 Disable。停用之后窗口里没有跑 → 只说一声, 不红;
#    没停用却没跑 → 照旧红; 查不到状态 → 照旧红; 夜跑那两趟被停用 → 照旧红 (那是故障, 不是开关)。
FI_WF = "first-image-sync.yml"
stale = {**both_ok, FI_WF: [mkrun(72, "success")]}
code, out = run_with(stale, states={FI_WF: "disabled_manually"})
assert code == 0 and "被停用了" in out and FI_WF in out, f"⑬a 首图手动停用不该红: {code} {out}"
code, out = run_with(stale)
assert code == 1 and "一趟 schedule 都没有" in out, f"⑬b 首图没停用却没跑该红: {code} {out}"
code, out = run_with(stale, states={FI_WF: RuntimeError("HTTP Error 502")})
assert code == 1 and "一趟 schedule 都没有" in out, f"⑬c 查不到状态不许当成停用: {code} {out}"
code, out = run_with({"daily-sync.yml": [mkrun(72, "success")], "features-sync.yml": [mkrun(5, "success")]},
                     states={"daily-sync.yml": "disabled_manually"})
assert code == 1 and "一趟 schedule 都没有" in out, f"⑬d 夜跑被停用照样红: {code} {out}"
code, out = run_with({**both_ok, FI_WF: [mkrun(5, "failure")]}, states={FI_WF: "disabled_manually"})
assert code == 1 and "没有一趟成功" in out, f"⑬e 窗口里跑了没成, 不因为之后停用就放过: {code} {out}"

# ⑭ 工作台快照 (W-63, docs/35 第 4 节) 的停法也是在 Actions 里 Disable: 停用之后窗口里没有兜底定时 → 只说一声, 不红;
#    没停用却没跑 → 红; 有一趟跑成了 → OK (多数趟起来看一眼就结束, 也是 success; 没拍成的那一趟自己红、自己发邮件)。
WB_WF = "workbench-snapshot.yml"
code, out = run_with({**both_ok, WB_WF: [mkrun(72, "success")]}, states={WB_WF: "disabled_manually"})
assert code == 0 and "被停用了" in out and WB_WF in out, f"⑭a 工作台快照手动停用不该红: {code} {out}"
code, out = run_with({**both_ok, WB_WF: [mkrun(72, "success")]})
assert code == 1 and "一趟 schedule 都没有" in out and WB_WF in out, f"⑭b 工作台快照没停用却没跑该红: {code} {out}"
code, out = run_with({**both_ok, WB_WF: [mkrun(9, "success")]})
assert code == 0 and f"({WB_WF}): OK" in out, f"⑭c 兜底定时跑完了该绿: {code} {out}"

# ⑮ D-198: daily-sync / features-sync 也数 tv-worker 派的 nightly 那一趟; 闸说不跑的那一趟 (绿的、入库那一步没跑) 不算。
DS = "daily-sync.yml"
feat_ok = {"features-sync.yml": [mkrun(5, "success")]}
code, out = run_with({DS: [mkrun(3, "success", jobs=NO_OP), mkrun(20, "success", event="nightly")], **feat_ok})
assert code == 0 and f"({DS}): OK" in out, f"⑮a nightly 入了库、晚到的定时闸说不跑 → 绿: {code} {out}"
code, out = run_with({DS: [mkrun(20, "success", event="nightly")], **feat_ok})
assert code == 0 and f"({DS}): OK" in out, f"⑮b 只有 nightly 也算: {code} {out}"
code, out = run_with({DS: [mkrun(3, "success", jobs=NO_OP), mkrun(40, "success", event="nightly")], **feat_ok})
assert code == 1 and "一趟 schedule 都没有" in out, f"⑮c 窗口里只有闸说不跑的那一趟 = 没跑: {code} {out}"
code, out = run_with({DS: [mkrun(3, "success", jobs=NO_OP), mkrun(20, "cancelled", event="nightly", jobs=NEVER_RAN)],
                      **feat_ok})
assert code == 1 and "没有一趟成功" in out, f"⑮d nightly 被挤掉、定时闸说不跑 → 红: {code} {out}"
code, out = run_with({DS: [mkrun(5, "success", event="workflow_dispatch"), mkrun(72, "success")], **feat_ok})
assert code == 1 and "一趟 schedule 都没有" in out, f"⑮e 手动点的 (标题不带 nightly) 不算: {code} {out}"
code, out = run_with({DS: [mkrun(5, "success")], "features-sync.yml": [mkrun(4, "success", jobs=NO_OP)]})
assert code == 1 and "features-sync.yml" in out, f"⑮f features-sync 也不认闸说不跑的那一趟: {code} {out}"
code, out = run_with({DS: [mkrun(5, "success")], **feat_ok}, error={"jobs": "HTTP Error 403: Forbidden"})
assert code == 1 and "看门狗这一趟对它是瞎的" in out, f"⑮g 读不到 job 不许当成没问题: {code} {out}"
code, out = run_with({DS: [mkrun(5, "success")], **feat_ok, WB_WF: [mkrun(9, "success")]})
assert code == 0 and f"({WB_WF}): OK" in out, f"⑮h 没有 nightly 时和以前一样: {code} {out}"
# 首图 (12-22 起也由 tv-worker 准点派): nightly 那一趟算数, 晚到的定时闸说不跑的那一趟不算
code, out = run_with({**both_ok, FI_WF: [mkrun(3, "success", jobs=NO_OP), mkrun(8, "success", event="nightly")]})
assert code == 0 and f"({FI_WF}): OK" in out, f"⑮i 首图的 nightly 跑过了 → 绿: {code} {out}"
code, out = run_with({**both_ok, FI_WF: [mkrun(8, "success", event="nightly")]})
assert code == 0 and f"({FI_WF}): OK" in out, f"⑮j 首图只有 nightly 也算: {code} {out}"
code, out = run_with({**both_ok, FI_WF: [mkrun(3, "success", jobs=NO_OP), mkrun(40, "success", event="nightly")]})
assert code == 1 and "一趟 schedule 都没有" in out, f"⑮k 首图窗口里只有闸说不跑的那一趟 = 没跑: {code} {out}"

# ⑯ 12-22 (D-269): 数 nightly 的那三个按「格」看, 哪一晚跑完了没有一趟跑成就点名哪一晚。钟和时刻都写死, 不靠真钟。
#    12-22 真出过: 02:20 的夜跑红了, 04:10 看门狗起来, 前一晚 02:20 那趟成功的还在 26 小时里, 报了正常 (⑯a 就是它)。
def at(day, hh, mm=0):
    return dt.datetime(2026, 12, day, hh, mm, tzinfo=dt.timezone.utc)
def run_at(start, mins, conclusion, now_at, **kw):
    """start 起、跑了 mins 分钟的一趟; now_at 时还没跑完的 conclusion 是空的。"""
    end = start + dt.timedelta(minutes=mins)
    r = mkrun(0, conclusion if end <= now_at else None, status="completed" if end <= now_at else "in_progress", **kw)
    f = "%Y-%m-%dT%H:%M:%SZ"
    return {**r, "created_at": start.strftime(f), "run_started_at": start.strftime(f), "updated_at": min(end, now_at).strftime(f)}
def watch(now_at, daily, **others):
    clock = f"dt.datetime({now_at.year}, {now_at.month}, {now_at.day}, {now_at.hour}, {now_at.minute}, tzinfo=dt.timezone.utc)"
    frozen = src.replace("dt.datetime.now(dt.timezone.utc)", clock)
    assert frozen != src and "datetime.now(" not in frozen, "看门狗换了取现在时刻的写法 —— 同步改这条守卫"
    feat = [run_at(at(d, 12, 50), 60, "success", now_at, event="nightly") for d in (20, 21, 22) if at(d, 12, 50) <= now_at]
    return run_with({DS: [run_at(s, m, c, now_at, **{"event": "nightly", **kw}) for s, m, c, kw in daily],
                     "features-sync.yml": feat, **{k.replace("_", "-") + ".yml": v for k, v in others.items()}}, code_src=frozen)
ok21, red22 = (at(21, 2, 20), 80, "success", {}), (at(22, 2, 20), 71, "failure", {})
code, out = watch(at(22, 4, 10), [ok21, red22])
assert code == 1 and f"({DS}): 12-22 02:17 UTC 那一晚跑完了, **没有一趟成功** (failure)" in out, \
    f"⑯a 昨晚成功的还在窗口里, 今晚红了照样要报: {code} {out}"
assert "12-21 02:17" not in out and "1 趟有问题" in out, f"⑯a 只点名红的那一晚: {out}"
code, out = watch(at(22, 4, 10), [ok21, (at(22, 2, 20), 71, "success", {})])
assert code == 0 and f"({DS}): OK" in out, f"⑯b 两晚都跑成 → 绿: {code} {out}"
code, out = watch(at(22, 4, 10), [ok21, (at(22, 2, 20), 100, "cancelled", {})])
assert code == 1 and "12-22 02:17 UTC 那一晚跑完了" in out and "(cancelled)" in out, \
    f"⑯a2 撞超时被取消 (GitHub 不发邮件, 看门狗当初就是为它做的), 前一晚是绿的也要报: {code} {out}"
gone22 = (at(22, 2, 20), 2, "cancelled", {"jobs": NEVER_RAN})
code, out = watch(at(22, 4, 10), [ok21, gone22, (at(22, 2, 45), 60, "success", {})])
assert code == 0, f"⑯c 被挤掉了又派一趟、跑成了 → 这一晚算好: {code} {out}"
code, out = watch(at(22, 4, 10), [ok21, gone22, (at(22, 3, 30), 60, "failure", {})])
assert code == 0, f"⑯d 又派的那一趟还在跑 → 等它, 下一轮再看: {code} {out}"
code, out = watch(at(22, 4, 10), [ok21, red22, (at(22, 3, 40), 20, "success", {"event": "workflow_dispatch"})])
assert code == 1 and "那一晚跑完了" in out, f"⑯e 手动补跑成了也要报 (补没补齐看门狗不知道): {code} {out}"
code, out = watch(at(22, 4, 10), [(at(21, 2, 20), 71, "failure", {}), (at(22, 0, 10), 1, "success", {"event": "schedule", "jobs": NO_OP}),
                                  (at(22, 2, 20), 80, "success", {})])
assert code == 1 and "12-21 02:17 UTC 那一晚跑完了" in out, f"⑯f 晚到的定时闸说不跑, 那个绿盖不住红的那一晚: {code} {out}"
#    看门狗自己起跑也会漂: 上一趟 12-21 02:30 起 (那晚的夜跑还在跑), 这一趟 12-22 17:00 才起, 中间隔 38 小时, 只看 26 小时会漏
late = [(at(21, 2, 20), 71, "failure", {}), (at(22, 2, 20), 80, "success", {})]
prev = lambda *a: [run_at(at(22, 17), 1, "success", at(22, 17), title="Sync watchdog"),      # 这一趟自己, 还在跑  # noqa: E731
                   run_at(at(*a), 1, "success", at(22, 17), title="Sync watchdog")]
code, out = watch(at(22, 17), late, sync_watchdog=prev(21, 2, 30))
assert code == 1 and "12-21 02:17 UTC 那一晚跑完了" in out, f"⑯g 上一趟看门狗之后才跑完的红, 隔了一天半也要报: {code} {out}"
code, out = watch(at(22, 17), late, sync_watchdog=prev(21, 5, 0))
assert code == 0, f"⑯h 上一趟看门狗已经报过的 (在 26 小时以外), 不再报一遍: {code} {out}"
code, out = watch(at(22, 4, 10), [ok21, (at(22, 2, 20), 80, "success", {})],
                  workbench_snapshot=[run_at(at(21, 5), 2, "failure", at(22, 4, 10)), run_at(at(21, 13), 2, "success", at(22, 4, 10))])
assert code == 0 and "(workbench-snapshot.yml): OK" in out, f"⑯i 别的定时照旧: 窗口里有一趟成功就行: {code} {out}"

# ⑰ 从外面打开一次工作台 (D-274): 那段 shell 原样抠出来, 用假的 curl 跑。
import subprocess, tempfile
ping = next(s for s in steps if "WORKBENCH_URL" in s["run"])
assert steps.index(ping) == len(steps) - 1 and "cancelled()" in str(ping.get("if")), "⑰ 上面那步红了, 这一步也要照样跑"
assert ping["env"] == {"WORKBENCH_URL": "${{ secrets.WORKBENCH_URL }}"}, "⑰ 地址只能放 secret: 公开仓的日志谁都能看, 变量的值不打码"
def open_bench(answers, url="https://bench.example/"):
    """answers: 每次 curl 回的 (退出码, 正文)。返回 (退出码, 输出, curl 收到的参数)。"""
    with tempfile.TemporaryDirectory() as d:
        box = pathlib.Path(d)
        for i, (rc, body) in enumerate(answers, 1):
            (box / f"a{i}").write_text(f"printf '%s' '{body}'; exit {rc}\n", encoding="utf-8")
        (box / "curl").write_text('#!/bin/bash\necho "$*" >> "$BOX/calls"\n. "$BOX/a$(wc -l < "$BOX/calls")"\n', encoding="utf-8")
        (box / "sleep").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
        for f in ("curl", "sleep"):
            (box / f).chmod(0o755)
        r = subprocess.run(["bash", "-e", "-c", ping["run"]], capture_output=True, text=True,
                           env={**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "BOX": d, "WORKBENCH_URL": url})
        calls = box / "calls"
        return r.returncode, r.stdout + r.stderr, calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []
code, out, calls = open_bench([(0, "ok")])
assert code == 0 and len(calls) == 1 and calls[0].endswith(" https://bench.example/healthz") and "--max-time 15" in calls[0], f"⑰a 打得开→绿: {code} {out} {calls}"
code, out, calls = open_bench([(28, ""), (22, ""), (0, "ok")])
assert code == 0 and len(calls) == 3, f"⑰b 第三次打开了→绿: {code} {out}"
code, out, calls = open_bench([(28, "")] * 3)
assert code == 1 and len(calls) == 3 and "::error title=工作台打不开::" in out, f"⑰c 三次都没打开→红: {code} {out}"
code, out, calls = open_bench([(0, "<html>别的网页</html>")] * 3)
assert code == 1, f"⑰d 打开的不是工作台 (域名被别人占了、跳转了) →红: {code} {out}"
code, out, calls = open_bench([], url="")
assert code == 0 and not calls and "跳过" in out, f"⑰e 没配地址→说一声, 不红: {code} {out}"
assert "bench.example" not in "".join(open_bench([(28, "")] * 3)[1]), "⑰f 日志里不印地址"

print("  ✓ 看门狗自检: 都成功→绿 / 全失败或取消→红 / cron 没触发→红 / 新上线→放行 /"
      " API 查不动→红 / 还在跑→放行 / 一个都没验成→红 / 在跑+失败→照报失败 /"
      " pending→当没跑完 / 单个 403 不被别人验成掩盖 / 在跑的不算验过 / 季度过了日子没跑→红 / 首图、工作台快照手动停用→放行 /"
      " nightly 算、闸说不跑的不算 (D-198) / 夜跑按格看, 哪一晚红了点名哪一晚 (12-22) /"
      " 工作台从外面打得开→绿, 三次打不开或打开的是别的→红, 没配地址→跳过 (D-274)")
