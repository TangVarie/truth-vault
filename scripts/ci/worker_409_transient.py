# worker 忙时回 409。worker_fail_kind() 若把它判成 systemic,
# 第一批就 409 会让整趟同步报红 —— 加锁反而制造了告警噪音。
#
# ⚠️ 有【多份】worker_fail_kind() 定义, 各自内联在自己那步的 shell 里:
#    daily-sync 的 essence 一份、curate 一份, features-sync 一份。本测试最初用
#    re.search 只取第一份 —— 于是 essence 那份补了 409、curate 那份没补,
#    测试照样全绿。codex PR#104 review 抓到了漏的那份。
#    现在【扫所有 workflow 文件】并遍历每一份 —— 上一版把路径钉死在
#    daily-sync.yml 上, D-073 把特征层拆去 features-sync.yml 之后那一份就悄悄
#    脱离了本守卫(daily-sync 剩 2 份仍满足下限, 绿着)。
# 反证: 把任一份里的 409 从 transient 那行删掉, 本步会指名道姓报出是哪个文件第几份。
import glob, re, subprocess, textwrap, pathlib
defs = []   # [(file, body)]
for f in sorted(glob.glob(".github/workflows/*.yml") + glob.glob(".github/workflows/*.yaml")):
    yml = pathlib.Path(f).read_text(encoding="utf-8")
    for m in re.finditer(r"( *)worker_fail_kind\(\) \{.*?\n\1\}", yml, re.S):
        defs.append((f, textwrap.dedent(m.group(0))))
files = {f for f, _ in defs}
# D-100 之后 daily-sync 的 essence / curate 直连中转站, 不再经 worker, 也就没有这份分类器;
# 只剩 features-sync 的 (模型那一步、D-197 的 code:v2 那一步各一份)。以后哪一步再接 worker, 就把它的文件加回下面的 want。
assert len(defs) >= 1, (
    f"只找到 {len(defs)} 份 worker_fail_kind() —— 期望 features-sync 一份。"
    f"少了就是特征层那步不再做失败分类了, 或正则失配, 两种都不能放过。(找到的文件: {sorted(files)})"
)
for want in (".github/workflows/features-sync.yml",):
    assert want in files, f"{want} 里一份 worker_fail_kind() 都没有 —— 那一趟不再做失败分类了?"
cases = {
    ("0", "409"): "transient",   # worker 忙 → 幂等下轮续
    ("0", "502"): "transient",
    ("28", "000"): "transient",  # curl 超时
    ("0", "401"): "systemic",    # 鉴权坏 → 必须红
    ("0", "404"): "systemic",
    ("6", "000"): "systemic",    # DNS 挂 = URL 配坏
}
for i, (src, fn) in enumerate(defs, 1):
    for (rc, code), want in cases.items():
        got = subprocess.run(["bash", "-c", f"{fn}\nworker_fail_kind {rc} {code}"],
                             capture_output=True, text=True).stdout.strip()
        assert got == want, (
            f"第 {i}/{len(defs)} 份分类器({src}): curl_rc={rc} HTTP={code} → {got!r}, 期望 {want!r}"
        )
    print(f"  ✓ 第 {i}/{len(defs)} 份 worker_fail_kind ({src}): {len(cases)}/{len(cases)} 用例通过")
print(f"\n夜跑失败分类: {len(defs)} 份 × {len(cases)} 用例全通过")
