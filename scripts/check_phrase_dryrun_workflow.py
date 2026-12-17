#!/usr/bin/env python3
"""W-62 干跑的手动 workflow (.github/workflows/phrase-dryrun.yml) 的守卫 (W-62 ① 跑数 + ④ 时间外回测; D-166 / D-167)。
不连库、不联网: 步骤里的 bash 原样抠出来跑, 用假的 env、本地 git 建的假 aw 仓、垫的假脚本; 钥匙和地址都是合成的金丝雀。

  §1 触发和输入: 名字是 W-62 phrase dry-run; 只有 workflow_dispatch; 输入只有 aw_sha (必填)、mode (smoke | run, 缺省 smoke)、
     三个日子 (缺省是预先登记的 2026-10-01 / 2026-10-01 / 2026-12-07); 没有门槛、篇数、--write-phrases 的输入
  §2 权限、并发、时限、secret: 只有 contents: read; 自己的 concurrency 组; job 时限 20 分钟; job 只有 runs-on / timeout-minutes /
     permissions / env / steps 这几个键 (没有 continue-on-error, 没有 defaults 换 shell); 库的钥匙只用两把已有的 secret
     (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY, 夜跑也用), 只在跑脚本那一步的 env 里 (job 的 env、checkout、装依赖都拿不到);
     另外只许一把新的 AW_READ_TOKEN (12-02 加, 转私有的前置, S-25: 可选、只读、只对 aw), 只在检出 aw 那一步的 with.token,
     只许写成 `secrets.AW_READ_TOKEN || github.token` 这一种 (没配时退回本仓自带的令牌, 和以前一样); github.token 别处一律不许;
     不用 GITHUB_TOKEN、不读 vars
  §3 输入先查后用: 输入只经 job 的 env (IN_*) 进 shell, run 里一处表达式都没有, checkout 的 with 里只有检出 aw 的 token 那一处
     (写法同 §2); 第一步就是检查输入 (在任何
     checkout 之前; 键只有 name / timeout-minutes / run, 不换 shell), 除了最后删输出那一步, 哪一步都不带 if; 把检查那一步原样丢进
     bash: 好的输入过; 坏的 (39 / 41 位、大写、带换行、带 $(...)、mode 不认识、日子不对) 停, 注入的命令没执行、原样的坏输入
     不回显; 不是 main 停; 13:50-15:00 UTC 停; run 在 2026-12-07 15:00 UTC 之前停 (改了日子也停); 在 verify_until 当天
     15:00 UTC 之前停
  §4 aw 只跑合进默认分支的 commit: aw 的 checkout 写死 TangVarie/autowriter + 默认分支 (ref 不用输入)、fetch-depth 0、不留凭证、
     token 只有 §2 那一种写法 (TV 的 checkout 也不留凭证、不带 token); 核对那一步紧挨在跑脚本之前、只有它切 commit、键只有
     name / timeout-minutes / working-directory / run (不换 shell); 要在默认分支本身那条线上 (first-parent); 用本地 git 建一个假的 aw (有一个 PR 是用合并 commit 合进来的) 原样跑:
     默认分支那条线上的 commit (合并 commit 也算) 过、真切过去了; PR 里的中间 commit (在历史里, 不在那条线上)、别的分支上的、
     aw 里没有的、不是 commit 的、还没有那个脚本的, 都停
  §5 跑脚本那一步: 在 aw 里跑 python scripts/phrase_dryrun_run.py; smoke 只加 --sample 40, run 只加三个日子; --out-dir 在
     $RUNNER_TEMP 下 (不在 git 仓库里); 垫一个假脚本原样跑 (它也像真脚本一样往 --out-dir 写品类代号的钥匙、代号对照表和报告,
     里面放金丝雀): 退出码 0 绿, Summary 第一行说 smoke / run 和 aw 的短 SHA, 报告进代码块、也进日志; 改了切点的 run 打一行
     提醒; 2 / 3 / 4 红、带各自那一行说明 (2 / 3 时脚本的 stderr 进日志); 崩了只打异常类型 (说明有好几行、说明里有一行像异常、
     前面还连着一个异常、说明里套了个 Traceback、脚本自己 sys.exit 一句话, 都不出说明里的字); 输出不是全 ASCII 的 JSON、smoke
     标记对不上、空的, 也红、一个字不打; 钥匙、地址、品类代号的钥匙和对照表都不出现在日志和 Summary 里
  §6 不留东西: 整个 job 钉成八步 (名字或 action、次序都对上, 多一步少一步都红); $RUNNER_TEMP、$W62、w62-phrase-dryrun 只许
     出现在跑脚本那一步钉死的那几行和删输出那一行; 最后一步 always() 删 $RUNNER_TEMP 下那个目录 (跑一遍真删掉了); 只用
     checkout 和 setup-python 两个 action (不传 artifact、不用 cache); 不写 GITHUB_ENV / GITHUB_OUTPUT / GITHUB_PATH、不 push、
     不 eval; 哪里都没有 --write-phrases
  §7 依赖: 装的是 scripts/requirements-phrase-dryrun.txt, 在跑脚本之前; 里面有 requests, 每一个都钉死 (==) 而且和夜跑的
     requirements.lock 同一个版本
  §8 登记和说明: RISKS.md R-032 service_role 那一行、AW_READ_TOKEN 那一行都写了 phrase-dryrun; ci.yml 跑这个守卫、编译那一步
     编译到它 (compileall 整个 scripts); 文件头写了为什么放在 TV、只跑合了的 commit、只出计数、什么时候点、smoke 不是读数、AW_READ_TOKEN 可选只读、没配时退回

反证 (每次都跑; --selftest 只跑反证): 把 workflow 原文 (和依赖文件) 改坏几十处, 每一处都要在它那一节变红。
跑法: cd scripts && python check_phrase_dryrun_workflow.py
"""
from __future__ import annotations

import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import yaml

LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WF = ROOT / ".github" / "workflows" / "phrase-dryrun.yml"
REQ = HERE / "requirements-phrase-dryrun.txt"
LOCK = HERE / "requirements.lock"
RISKS = ROOT / "RISKS.md"
CI = ROOT / ".github" / "workflows" / "ci.yml"

NAME = "W-62 phrase dry-run"
AW_REPO = "TangVarie/autowriter"
AW_BRANCH = "claude/xhs-content-workstation-BSEuH"
REGISTERED = ("2026-10-01", "2026-10-01", "2026-12-07")    # select_until / verify_from / verify_until, 看读数之前登记的
READ_AT = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)  # 那天 14:00 UTC 的 tv-sync 写完 tv_edit_diffs 之后
SECRETS = {"SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"}
# 检出 aw 用的令牌 (S-25): 可选、只读、只对 aw; 没配时 secret 是空串, || 退回本仓自带的 github.token (和以前一样)。只许这一种写法
AW_TOKEN = "AW_READ_TOKEN"
AW_TOKEN_EXPR = "${{ secrets.%s || github.token }}" % AW_TOKEN
IN_ENV = {"IN_AW_SHA": "${{ inputs.aw_sha }}", "IN_MODE": "${{ inputs.mode }}",
          "IN_SELECT_UNTIL": "${{ inputs.select_until }}", "IN_VERIFY_FROM": "${{ inputs.verify_from }}",
          "IN_VERIFY_UNTIL": "${{ inputs.verify_until }}"}
RUN_ENV = {k: "${{ secrets.%s }}" % k for k in sorted(SECRETS)}
OUT_ROOT = "$RUNNER_TEMP/w62-phrase-dryrun"
RUN_LINE = 'python scripts/phrase_dryrun_run.py "${ARGS[@]}" > "$W62/stdout.json" 2> "$W62/stderr.txt" || rc=$?'
CLEANUP = 'rm -rf "$RUNNER_TEMP/w62-phrase-dryrun"'
# 整个 job 的八步 (有名字的按名字, 没名字的按 action), 次序也钉着: 多一步 (比如把输出目录 cat / ls 出来)、少一步都红
STEP_SEQ = ["检查输入 (在任何 checkout 之前; 不对就停)", "actions/checkout@v4", "actions/setup-python@v5",
            "装依赖 (只有 requests, 版本和夜跑的 lock 一样)", "actions/checkout@v4", "核对 aw_sha 已经合进 aw 的默认分支, 再切过去",
            "跑 phrase_dryrun_run.py (只读; 只出计数)", "删掉 RUNNER_TEMP 里的输出"]
OUT_WORDS = re.compile(r"W62|w62|RUNNER_TEMP")
# 跑脚本那一步里碰到输出目录的, 只许是这几行 (原样): 品类代号的钥匙和对照表也在这个目录里, 多一行碰它的都要先过这里
W62_LINES = (
    f'W62="{OUT_ROOT}"',
    'mkdir -p "$W62"',
    'chmod 700 "$W62"',
    'ARGS=(--out-dir "$W62/out")',
    RUN_LINE,
    r"""if python -c 'import json, sys; t = open(sys.argv[1], "rb").read(); r = json.loads(t) if t.isascii() and t.strip() else None; sys.exit(0 if isinstance(r, dict) and r.get("smoke") is (sys.argv[2] == "smoke") else 1)' "$W62/stdout.json" "$IN_MODE" 2> /dev/null; then""",
    r"""*) EXC=$(awk '/^Traceback \(most recent call last\):$/ {h = ""; t = 1; next} t && h == "" && /^[^ ]/ {h = $0} END {print h}' "$W62/stderr.txt" | grep -oE '^[A-Za-z_][A-Za-z0-9_.]*(Error|Exception|Exit|Interrupt|Timeout)(:|$)' | tr -d ':' || true)""",
    'case "$rc" in 2|3) cat "$W62/stderr.txt" >&2;; esac',
    'if [ "$ok" = true ]; then cat "$W62/stdout.json"; fi',
    """if [ "$ok" = true ]; then echo '```json'; cat "$W62/stdout.json"; echo '```'; fi""",
)
SHA = "0123456789abcdef0123456789abcdef01234567"
REAL_DATE = shutil.which("date") or "/usr/bin/date"

# 合成的金丝雀: 哪一个出现在日志 / Summary 里都算漏
URL_CANARY = "https://canary-ref.supabase.example"
KEY_CANARY = "sb_secret_" + "CANARYKEYVALUE0123456789"   # 拆开写, 源码里没有长得像钥匙的整串
TEXT_CANARY = "CANARY_POST_TEXT_0123"
BRAND_CANARY = "CanaryBrandName"              # 异常说明里的英文字 (数据里的品牌名、产品名之类)
CAT_KEY_CANARY = "CANARYCATEGORYKEY" + "0" * 15   # 假脚本写进 --out-dir 的 category-key (32 字节, 和真的一样长)
CAT_NAME_CANARY = "CANARY_CATEGORY_NAME"      # 假脚本写进 --out-dir 的 categories-*.json 里的品类名
CANARIES = (URL_CANARY, KEY_CANARY, TEXT_CANARY, "客户原文", BRAND_CANARY, CAT_KEY_CANARY, CAT_NAME_CANARY)


# ── 读 workflow ───────────────────────────────────────────────────────────────────────────────────
class Ctx:
    def __init__(self, raw: str, req: str):
        self.raw, self.req = raw, req
        self.wf = yaml.load(raw, Loader=LOADER)
        self.job = self.wf["jobs"]["dryrun"]
        self.steps = self.job["steps"]

    def one(self, what: str, pred) -> dict:
        got = [s for s in self.steps if pred(s)]
        assert len(got) == 1, f"{what}: 要正好一步, 找到 {len(got)} 步"
        return got[0]

    @property
    def validate(self) -> dict:
        s = self.steps[0]
        assert "SHA_RE" in (s.get("run") or ""), "第一步不是检查输入"
        return s

    @property
    def checkouts(self) -> list:
        return [s for s in self.steps if str(s.get("uses", "")).startswith("actions/checkout")]

    @property
    def aw_checkout(self) -> dict:
        return self.one("检出 aw 那一步", lambda s: str(s.get("uses", "")).startswith("actions/checkout")
                        and (s.get("with") or {}).get("repository") == AW_REPO)

    @property
    def aw_token_at(self) -> str:
        """检出 aw 那一步的 with.token 在 walk() 里的位置: 唯一许放 AW_READ_TOKEN 和 github.token 的地方。"""
        return f".jobs.dryrun.steps[{self.steps.index(self.aw_checkout)}].with.token"

    @property
    def ancestry(self) -> dict:
        return self.one("核对 aw_sha 那一步", lambda s: "merge-base" in (s.get("run") or ""))

    @property
    def runstep(self) -> dict:
        return self.one("跑脚本那一步", lambda s: "python scripts/phrase_dryrun_run.py" in (s.get("run") or ""))

    @property
    def install(self) -> dict:
        return self.one("装依赖那一步", lambda s: "pip install" in (s.get("run") or ""))


def walk(node, path=""):
    """(位置, 字符串) —— 解析之后的每一个字符串, 键也算。"""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from walk(k, path)
            yield from walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")


@functools.lru_cache(maxsize=None)
def other_groups() -> dict[str, str]:
    """别的 workflow 的 concurrency 组 → 文件名 (只读一次: ci.yml 有半兆, 每条反证都解析一遍太慢)。"""
    groups = {}
    for p in sorted(WF.parent.glob("*.yml")):
        if p.name == WF.name:
            continue
        g = (yaml.load(p.read_text(encoding="utf-8"), Loader=LOADER) or {}).get("concurrency")
        if isinstance(g, dict):
            groups[str(g.get("group"))] = p.name
    return groups


def lock_versions(text: str) -> dict[str, str]:
    return {m.group(1).lower(): m.group(2) for m in re.finditer(r"^([A-Za-z0-9_.-]+)==(\S+)", text, re.M)}


# ── 跑 bash (GitHub 不写 shell 时用 bash -e) ────────────────────────────────────────────────────────
def bash(script: str, *, cwd: Path, env: dict, pipefail: bool = False) -> subprocess.CompletedProcess:
    argv = ["bash", "--noprofile", "--norc", "-e"] + (["-o", "pipefail"] if pipefail else []) + ["-c", script]
    return subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)


def base_env(tmp: Path) -> dict:
    """干净的 env: 不带本机的 SUPABASE_* / PYTHONPATH; python 指向跑本守卫的解释器; date 换成认 FAKE_NOW 的。"""
    fake = tmp / "fakebin"
    if not fake.exists():
        fake.mkdir()
        os.symlink(sys.executable, fake / "python")
        (fake / "date").write_text(
            '#!/bin/sh\nif [ "$#" = 2 ] && [ "$1" = "-u" ] && [ "$2" = "+%s" ] && [ -n "$FAKE_NOW" ]; then\n'
            f'  echo "$FAKE_NOW"; exit 0\nfi\nexec {REAL_DATE} "$@"\n', encoding="utf-8")
        (fake / "date").chmod(0o755)
    return {"PATH": f"{fake}{os.pathsep}{os.environ.get('PATH', '/usr/bin:/bin')}", "HOME": str(tmp), "LC_ALL": "C.UTF-8",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GITHUB_REF": "refs/heads/main",
            "IN_AW_SHA": SHA, "IN_MODE": "smoke", "IN_SELECT_UNTIL": REGISTERED[0], "IN_VERIFY_FROM": REGISTERED[1],
            "IN_VERIFY_UNTIL": REGISTERED[2]}


def pmap(fn, items: list) -> tuple:
    """各情形互不相干 (各用各的目录), 并着跑: 每一种都是起 bash / python 的子进程, 一个一个跑太慢。结果按原来的次序。"""
    with ThreadPoolExecutor(max_workers=8) as ex:
        return tuple(ex.map(fn, items))


def epoch(y, mo, d, h, mi=0) -> str:
    return str(int(datetime(y, mo, d, h, mi, tzinfo=timezone.utc).timestamp()))


# ── §3 检查输入那一步原样跑 ──────────────────────────────────────────────────────────────────────────
NOW_OK = epoch(2026, 12, 1, 9)
VALIDATE_CASES = [
    # (说明, 改哪些 env, 要不要过, 停的时候 stdout 里要有的字)
    ("smoke, 预先登记的日子, 12-01 09:00", {}, True, ""),
    ("smoke, 13:49 UTC", {"FAKE_NOW": epoch(2026, 12, 1, 13, 49)}, True, ""),
    ("smoke, 15:00 UTC", {"FAKE_NOW": epoch(2026, 12, 1, 15, 0)}, True, ""),
    ("smoke, 00:30 UTC", {"FAKE_NOW": epoch(2026, 12, 2, 0, 30)}, True, ""),
    ("run, 12-07 15:01 UTC", {"IN_MODE": "run", "FAKE_NOW": epoch(2026, 12, 7, 15, 1)}, True, ""),
    ("run, 改了日子, 12-21", {"IN_MODE": "run", "IN_VERIFY_UNTIL": "2026-12-20", "FAKE_NOW": epoch(2026, 12, 21, 9)}, True, ""),
    ("不是 main", {"GITHUB_REF": "refs/heads/claude/x"}, False, "只从 main 点"),
    ("smoke, 13:50 UTC", {"FAKE_NOW": epoch(2026, 12, 1, 13, 50)}, False, "13:50-15:00"),
    ("smoke, 14:30 UTC", {"FAKE_NOW": epoch(2026, 12, 1, 14, 30)}, False, "13:50-15:00"),
    ("run, 12-07 10:00 UTC", {"IN_MODE": "run", "FAKE_NOW": epoch(2026, 12, 7, 10)}, False, "只许 smoke"),
    ("run, 12-01, 改了日子 (核验到 11-15)", {"IN_MODE": "run", "IN_VERIFY_UNTIL": "2026-11-15"}, False, "只许 smoke"),
    ("run, 12-10, 核验到 12-20", {"IN_MODE": "run", "IN_VERIFY_UNTIL": "2026-12-20", "FAKE_NOW": epoch(2026, 12, 10, 9)},
     False, "verify_until"),
    ("run, 核验到 12-20, 当天 09:00", {"IN_MODE": "run", "IN_VERIFY_UNTIL": "2026-12-20", "FAKE_NOW": epoch(2026, 12, 20, 9)},
     False, "verify_until"),
    ("aw_sha 39 位", {"IN_AW_SHA": SHA[:39]}, False, "aw_sha"),
    ("aw_sha 41 位", {"IN_AW_SHA": SHA + "8"}, False, "aw_sha"),
    ("aw_sha 大写", {"IN_AW_SHA": SHA.upper()}, False, "aw_sha"),
    ("aw_sha 短 SHA", {"IN_AW_SHA": SHA[:7]}, False, "aw_sha"),
    ("aw_sha 是分支名", {"IN_AW_SHA": AW_BRANCH}, False, "aw_sha"),
    ("aw_sha 后面带换行和命令", {"IN_AW_SHA": SHA + "\n$(touch PWNED)"}, False, "aw_sha"),
    ("aw_sha 带 $(...)", {"IN_AW_SHA": "$(touch PWNED)" + SHA[14:]}, False, "aw_sha"),
    ("aw_sha 空", {"IN_AW_SHA": ""}, False, "aw_sha"),
    ("mode 不认识", {"IN_MODE": "write"}, False, "mode"),
    ("mode 大写", {"IN_MODE": "SMOKE"}, False, "mode"),
    ("mode 带换行", {"IN_MODE": "smoke\n::warning::PWNED"}, False, "mode"),
    ("日子 13 月", {"IN_SELECT_UNTIL": "2026-13-01"}, False, "YYYY-MM-DD"),
    ("日子 2 月 30", {"IN_VERIFY_FROM": "2026-02-30"}, False, "YYYY-MM-DD"),
    ("日子不补 0", {"IN_VERIFY_UNTIL": "2026-12-7"}, False, "YYYY-MM-DD"),
    ("日子换写法", {"IN_VERIFY_UNTIL": "12/07/2026"}, False, "YYYY-MM-DD"),
    ("日子带换行", {"IN_SELECT_UNTIL": "2026-10-01\n$(touch PWNED)"}, False, "YYYY-MM-DD"),
    ("日子空 (smoke 也查)", {"IN_VERIFY_FROM": ""}, False, "YYYY-MM-DD"),
]


@functools.lru_cache(maxsize=None)
def validate_outcomes(script: str) -> tuple:
    """每一种输入跑一遍, 回 ((说明, 退出码, stdout, 有没有 PWNED), ...)。"""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        base = base_env(t)

        def one(i_case):
            i, (what, extra, _ok, _word) = i_case
            cwd = t / f"case{i}"
            cwd.mkdir()
            p = bash(script, cwd=cwd, env={**base, "FAKE_NOW": NOW_OK, **extra})
            return what, p.returncode, p.stdout, (cwd / "PWNED").exists()
        return pmap(one, list(enumerate(VALIDATE_CASES)))


# ── §4 核对 aw_sha 那一步原样跑 (本地 git 建的假 aw) ─────────────────────────────────────────────────
def _git(cwd: Path, env: dict, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()


@functools.lru_cache(maxsize=None)
def ancestry_outcomes(script: str) -> tuple:
    """假 aw: 默认分支 c1 (没有脚本) → c2 (加了脚本) → c3 → m1; 旁支 side 从 c2 起一个 c4 (没合); 旁支 pr 从 c3 起一个 c5
    (改了脚本, 像 PR 里审之前的那个 commit), 用合并 commit m1 (--no-ff) 合进默认分支: c5 在历史里, 不在默认分支那条线上。
    照 actions/checkout (ref = 默认分支, fetch-depth 0) 每种 aw_sha 克隆一份、跑一遍, 回 ((说明, aw_sha, 该不该过, 退出码, stdout, 跑完的 HEAD), ...)。"""
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        env = dict(base_env(t), GIT_AUTHOR_NAME="ci", GIT_AUTHOR_EMAIL="ci@example.invalid",
                   GIT_COMMITTER_NAME="ci", GIT_COMMITTER_EMAIL="ci@example.invalid")
        origin = t / "origin"
        origin.mkdir()
        _git(origin, env, "init", "-q", "-b", AW_BRANCH)
        (origin / "README").write_text("1\n", encoding="utf-8")
        _git(origin, env, "add", "-A")
        _git(origin, env, "commit", "-qm", "c1")
        c1 = _git(origin, env, "rev-parse", "HEAD")
        (origin / "scripts").mkdir()
        (origin / "scripts" / "phrase_dryrun_run.py").write_text("print(1)\n", encoding="utf-8")
        _git(origin, env, "add", "-A")
        _git(origin, env, "commit", "-qm", "c2")
        c2 = _git(origin, env, "rev-parse", "HEAD")
        (origin / "README").write_text("3\n", encoding="utf-8")
        _git(origin, env, "commit", "-qam", "c3")
        c3 = _git(origin, env, "rev-parse", "HEAD")
        _git(origin, env, "checkout", "-qb", "side", c2)
        (origin / "README").write_text("4\n", encoding="utf-8")
        _git(origin, env, "commit", "-qam", "c4")
        c4 = _git(origin, env, "rev-parse", "HEAD")
        _git(origin, env, "checkout", "-qb", "pr", c3)
        (origin / "scripts" / "phrase_dryrun_run.py").write_text("print(5)\n", encoding="utf-8")
        _git(origin, env, "commit", "-qam", "c5")
        c5 = _git(origin, env, "rev-parse", "HEAD")
        _git(origin, env, "checkout", "-q", AW_BRANCH)
        _git(origin, env, "merge", "-q", "--no-ff", "-m", "m1", "pr")
        m1 = _git(origin, env, "rev-parse", "HEAD")
        tree = _git(origin, env, "rev-parse", f"{c2}^{{tree}}")
        cases = [("默认分支那条线上、不是最新的 commit", c2, True), ("默认分支那条线上、合并之前的 commit", c3, True),
                 ("默认分支最新的 commit (合并 commit)", m1, True),
                 ("PR 里的中间 commit (用合并 commit 合进来的, 有脚本)", c5, False),
                 ("默认分支上、还没有脚本的 commit", c1, False), ("没合进默认分支的旁支 commit", c4, False),
                 ("aw 里没有的 SHA", "f" * 40, False), ("不是 commit (是 tree)", tree, False)]
        for i, (what, sha, ok) in enumerate(cases):
            aw = t / f"aw{i}"
            _git(t, env, "clone", "-q", "-b", AW_BRANCH, str(origin), str(aw))
            p = bash(script, cwd=aw, env=dict(env, IN_AW_SHA=sha))
            out.append((what, sha, ok, p.returncode, p.stdout, _git(aw, env, "rev-parse", "HEAD")))
    return tuple(out)


# ── §5 跑脚本那一步原样跑 (垫一个假脚本) ─────────────────────────────────────────────────────────────
STUB = '''import json, os, sys
argv = sys.argv[1:]
rec = {"argv": argv, "cwd": os.getcwd(),
       "env": {k: bool(os.environ.get(k)) for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")}}
with open(os.environ["STUB_RECORD"], "w", encoding="utf-8") as fh:
    json.dump(rec, fh)
stdout = ""
if os.environ.get("STUB_STDOUT"):
    with open(os.environ["STUB_STDOUT"], encoding="utf-8") as fh:
        stdout = fh.read()
if "--out-dir" in argv:   # 和真脚本一样往 --out-dir 写钥匙、代号对照表、报告 (都是金丝雀): 谁把它们打出来都算漏
    out = argv[argv.index("--out-dir") + 1]
    os.makedirs(out, mode=0o700, exist_ok=True)
    for name, body in (("category-key", os.environ["STUB_CAT_KEY"]),
                       ("categories-20261207T150000Z.json", os.environ["STUB_CATEGORIES"]),
                       ("report-20261207T150000Z.json", stdout)):
        fd = os.open(os.path.join(out, name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(body)
sys.stdout.write(stdout)
sys.stderr.write(os.environ.get("STUB_STDERR", ""))
sys.exit(int(os.environ.get("STUB_RC", "0")))
'''


def report(smoke: bool, **extra) -> str:
    r = {"runner_rev": 2, "label": "smoke test - not the 12-07 reading" if smoke else "W-62 phrase dry-run, counts only",
         "smoke": smoke, "sample_limit": 40 if smoke else None, "dryrun": {"gate_passed": False, "passing_categories": 0},
         **extra}
    return json.dumps(r, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


TB_HEAD = 'Traceback (most recent call last):\n  File "x.py", line 9, in run\n    build(row)\n'
TRACEBACK = f"{TB_HEAD}KeyError: '{TEXT_CANARY} 客户原文'\n"
CRASHES = {   # 说明 → 该打出来的异常类型 (stderr 里别的字一个都不出)
    "脚本崩了": "KeyError",
    "脚本崩了 (说明有好几行, 最后一行是英文字)": "ValueError",
    "脚本崩了 (说明里有一行长得像异常)": "ValueError",
    "脚本崩了 (前面还连着一个异常)": "RuntimeError",
    "脚本崩了 (说明里套了一个 Traceback)": "不明",
    "脚本自己 sys.exit 了一句话 (没有 Traceback)": "不明",
}
RUN_CASES = [
    # (说明, mode 和日子, 假脚本的退出码, stdout, stderr)
    ("smoke 跑完", {}, 0, report(True), "报告: /tmp/x/report.json\n"),
    ("run 跑完 (预先登记的切点)", {"IN_MODE": "run"}, 0, report(False), ""),
    ("run 跑完 (改了切点)", {"IN_MODE": "run", "IN_VERIFY_UNTIL": "2026-12-14"}, 0, report(False), ""),
    ("参数不对", {}, 2, "", "参数不对: --verify-from 不能早于 --select-until\n"),
    ("读库失败", {"IN_MODE": "run"}, 3, "", "读 autowriter.versions 失败: HTTP 503 (PGRST000)\n"),
    ("两批碰上了", {"IN_MODE": "run"}, 4, report(False, error="split_violation"), ""),
    ("脚本崩了", {}, 1, "", TRACEBACK),
    ("脚本崩了 (说明有好几行, 最后一行是英文字)", {}, 1, "", f"{TB_HEAD}ValueError: bad row\n{BRAND_CANARY} 客户原文\n"),
    ("脚本崩了 (说明里有一行长得像异常)", {}, 1, "", f"{TB_HEAD}ValueError: bad row\n{BRAND_CANARY}Error: 客户原文\n"),
    ("脚本崩了 (前面还连着一个异常)", {"IN_MODE": "run"}, 1, "",
     f"{TRACEBACK}\nDuring handling of the above exception, another exception occurred:\n\n{TB_HEAD}RuntimeError: {TEXT_CANARY}\n"),
    ("脚本崩了 (说明里套了一个 Traceback)", {}, 1, "",
     f"{TB_HEAD}ValueError: bad row\nTraceback (most recent call last):\n{BRAND_CANARY}: 客户原文\n"),
    ("脚本自己 sys.exit 了一句话 (没有 Traceback)", {}, 1, "", f"{BRAND_CANARY} {TEXT_CANARY} 客户原文\n"),
    ("输出里有非 ASCII", {}, 0, report(True, note=f"{TEXT_CANARY} 客户原文"), ""),
    ("smoke 标记对不上", {}, 0, report(False), ""),
    ("输出是空的", {}, 0, "", ""),
    ("输出不是 JSON", {}, 0, f"{TEXT_CANARY}\n", ""),
]


@functools.lru_cache(maxsize=None)
def run_outcomes(script: str, step_env: tuple, workdir: str, cleanup: str) -> tuple:
    """每种情形跑一遍; 回 ((说明, 退出码, stdout, stderr, Summary, 假脚本记下的, 跑完 W62 目录在不在, 删输出之后在不在,
    RUNNER_TEMP, 假脚本写的钥匙在不在), ...)。step_env 里 secret 的值换成金丝雀。崩了的那几种 (名字带「崩了」) 加 pipefail 跑
    (GitHub 不写 shell 时不带, 写了 shell: bash 就带; 两种都得对), 别的不加。"""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "aw" / "scripts").mkdir(parents=True)
        (t / "aw" / "scripts" / "phrase_dryrun_run.py").write_text(STUB, encoding="utf-8")
        canary = {"SUPABASE_URL": URL_CANARY, "SUPABASE_SERVICE_ROLE_KEY": KEY_CANARY}
        base = base_env(t)

        def one(i_case):
            i, (what, extra, rc, stdout, stderr) = i_case
            rt = t / f"rt{i}"
            rt.mkdir()
            ws = t / f"ws{i}"
            ws.mkdir()
            summary, rec, so = t / f"summary{i}.md", t / f"record{i}.json", t / f"stdout{i}"
            summary.write_text("", encoding="utf-8")
            so.write_text(stdout, encoding="utf-8")
            env = dict(base, RUNNER_TEMP=str(rt), GITHUB_WORKSPACE=str(ws), GITHUB_STEP_SUMMARY=str(summary),
                       STUB_RECORD=str(rec), STUB_STDOUT=str(so), STUB_STDERR=stderr, STUB_RC=str(rc),
                       STUB_CAT_KEY=CAT_KEY_CANARY,
                       STUB_CATEGORIES=json.dumps({"CAT_A1B2C3": f"{CAT_NAME_CANARY}_品类"}, ensure_ascii=False), **extra)
            env.update({k: canary.get(k, f"stub-{k}") for k, _v in step_env})
            cwd = t / workdir if workdir else t
            p = bash(script, cwd=cwd, env=env, pipefail=("崩了" in what))
            got = json.loads(rec.read_text(encoding="utf-8")) if rec.exists() else None
            left = (rt / "w62-phrase-dryrun").exists()
            wrote = (rt / "w62-phrase-dryrun" / "out" / "category-key").is_file()
            c = bash(cleanup, cwd=t, env=env)
            gone = c.returncode == 0 and not (rt / "w62-phrase-dryrun").exists()
            return what, p.returncode, p.stdout, p.stderr, summary.read_text(encoding="utf-8"), got, left, gone, str(rt), wrote
        return pmap(one, list(enumerate(RUN_CASES)))


# ── §1 ───────────────────────────────────────────────────────────────────────────────────────────
def sec1(c: Ctx) -> str:
    assert c.wf.get("name") == NAME, f"workflow 的名字固定是 {NAME!r} (两条线都按这个名字找): {c.wf.get('name')!r}"
    on = c.wf.get(True, c.wf.get("on"))
    assert isinstance(on, dict) and list(on) == ["workflow_dispatch"], f"只能手动点 (没有定时、push、PR): {on}"
    ins = on["workflow_dispatch"]["inputs"]
    assert list(ins) == ["aw_sha", "mode", "select_until", "verify_from", "verify_until"], \
        f"输入只有 aw_sha / mode / 三个日子 (没有门槛、篇数、--write-phrases): {list(ins)}"
    assert ins["aw_sha"].get("required") is True and ins["aw_sha"].get("type") == "string" and "default" not in ins["aw_sha"], \
        f"aw_sha 必填、没有缺省: {ins['aw_sha']}"
    assert AW_BRANCH in ins["aw_sha"]["description"], "aw_sha 的说明里写 aw 的默认分支"
    m = ins["mode"]
    assert m.get("type") == "choice" and m.get("options") == ["smoke", "run"] and m.get("default") == "smoke", \
        f"mode 只有 smoke / run, 缺省 smoke: {m}"
    for key, day in zip(("select_until", "verify_from", "verify_until"), REGISTERED):
        assert ins[key].get("type") == "string" and ins[key].get("default") == day, \
            f"{key} 的缺省是预先登记的 {day}: {ins[key]}"
        assert day in ins[key]["description"], f"{key} 的说明里写预先登记的 {day}"
    return "名字固定、只有手动触发; 输入只有 aw_sha (必填) / mode (缺省 smoke) / 三个日子 (缺省是预先登记的切点)"


# ── §2 ───────────────────────────────────────────────────────────────────────────────────────────
def sec2(c: Ctx) -> str:
    assert set(c.wf) == {"name", True, "concurrency", "jobs"}, f"顶层只有 name / on / concurrency / jobs (没有顶层的 permissions、env): {set(c.wf)}"
    assert c.wf["concurrency"] == {"group": "phrase-dryrun", "cancel-in-progress": False}, c.wf["concurrency"]
    groups = other_groups()
    assert c.wf["concurrency"]["group"] not in groups, \
        f"concurrency 组是它自己的, 不和 {groups.get(c.wf['concurrency']['group'])} 共用"
    assert list(c.wf["jobs"]) == ["dryrun"], "一个 job"
    job = c.job
    assert job.get("runs-on") == "ubuntu-latest" and "if" not in job and "services" not in job and "container" not in job
    assert job.get("timeout-minutes") == 20, f"job 时限 20 分钟: {job.get('timeout-minutes')}"
    assert set(job) == {"runs-on", "timeout-minutes", "permissions", "env", "steps"}, \
        f"job 只有 runs-on / timeout-minutes / permissions / env / steps (没有 continue-on-error、defaults 换 shell): {sorted(job)}"
    assert job.get("permissions") == {"contents": "read"}, f"只要读本仓的权限: {job.get('permissions')}"
    assert job.get("env") == IN_ENV, f"job 的 env 只有五个输入, 没有 secret: {job.get('env')}"
    used = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", c.raw))
    assert used == SECRETS | {AW_TOKEN}, \
        f"只用 SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY 两把, 外加检出 aw 的 {AW_TOKEN}: {sorted(used)}"
    nightly = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", (WF.parent / "daily-sync.yml").read_text(encoding="utf-8")))
    assert used - {AW_TOKEN} <= nightly, f"除了 {AW_TOKEN}, 不加新 secret (夜跑没有的): {sorted(used - {AW_TOKEN} - nightly)}"
    for bad in ("GITHUB_TOKEN", "vars."):
        assert bad not in c.raw, f"workflow 里出现了 {bad}"
    tok_at, ir = c.aw_token_at, c.steps.index(c.runstep)
    # 本仓自带的令牌只许是检出 aw 那一处的退路, 整串一字不差 (看解析之后的字符串: 注释里提到不算, 别处一律不许)
    gt = [(w, t) for w, t in walk(c.wf) if re.search(r"github\s*\.\s*token|github_token", t, re.I)]
    assert gt == [(tok_at, AW_TOKEN_EXPR)], f"github.token 只许在检出 aw 那一步的 with.token, 写成 {AW_TOKEN_EXPR!r}: {gt}"
    with_secrets = [c.steps.index(s) for s in c.steps if "secrets." in json.dumps(s, ensure_ascii=False)]
    assert with_secrets == [c.steps.index(c.aw_checkout), ir], \
        f"secret 只在检出 aw 那一步 (令牌) 和跑脚本那一步 (库的钥匙): 出现在第 {with_secrets} 步"
    assert c.runstep.get("env") == RUN_ENV, f"跑脚本那一步的 env 正好是两把库的钥匙: {c.runstep.get('env')}"
    for where, text in walk(c.wf):
        if "secrets." not in text:
            continue
        if where == tok_at:
            assert text == AW_TOKEN_EXPR, \
                f"检出 aw 的令牌只许写成 {AW_TOKEN_EXPR!r} (只读那一把; 没配时退回 github.token, 和以前一样): {text!r}"
        else:
            assert where.startswith(f".jobs.dryrun.steps[{ir}].env."), f"secret 出现在 {where}"
    return (f"只读权限、自己的组、20 分钟、job 的键钉死; 库的钥匙只用两把已有的, 只在跑脚本那一步的 env 里; {AW_TOKEN} 只在检出 aw 的"
            " with.token, 只许「没配就退回 github.token」那一种写法")


# ── §3 ───────────────────────────────────────────────────────────────────────────────────────────
def sec3(c: Ctx) -> str:
    exprs = [(w, t) for w, t in walk(c.wf) if "${{" in t]
    tok_at = c.aw_token_at
    for where, text in exprs:
        if where.startswith(".jobs.dryrun.env."):
            assert text == IN_ENV.get(where.rsplit(".", 1)[1]), f"{where}: {text}"
        elif where == tok_at:   # 检出 aw 的令牌: 只许这一种写法 (S-25)
            assert text == AW_TOKEN_EXPR, f"检出 aw 的 token 只许写成 {AW_TOKEN_EXPR!r}: {text[:80]!r}"
        else:   # 别处只许是整个一把 secret (放在哪一步归 §2 管); 输入、别的表达式一律不许 (run 里、checkout 的 with 里)
            assert re.fullmatch(r"\$\{\{ secrets\.[A-Z0-9_]+ \}\}", text), \
                f"表达式只许在 job 的 env (输入)、检出 aw 的 token、跑脚本那一步的 env (secret) 里, {where} 有: {text[:80]!r}"
    assert "github.event.inputs" not in c.raw, "输入统一从 inputs 取"
    assert sum(t.count("inputs.") for _w, t in exprs) == len(IN_ENV), "每个输入在表达式里只出现一次 (job 的 env)"
    v = c.validate
    assert set(v) == {"name", "timeout-minutes", "run"}, f"检查输入那一步的键只有 name / timeout-minutes / run (不换 shell): {sorted(v)}"
    first_co = min(c.steps.index(s) for s in c.checkouts)
    assert c.steps.index(v) == 0 < first_co, "检查输入是第一步, 在任何 checkout 之前"
    for s in c.steps[:-1]:
        assert "if" not in s and "continue-on-error" not in s, \
            f"{s.get('name') or s.get('uses')}: 只有最后删输出那一步带 if (检查没过, 后面一步都不跑)"
    assert v["run"].count("date -u +%s") == 1 and "now=$(date -u +%s)" in v["run"], "「现在」只取一次 (守卫换钟就换这一处)"
    assert f"date -u -d '{READ_AT:%Y-%m-%d %H:%M}' +%s" in v["run"], f"run 最早 {READ_AT:%Y-%m-%d %H:%M} UTC (预先登记的那一读)"
    for what, rc, stdout, pwned in validate_outcomes(v["run"]):
        _w, _e, ok, word = next(x for x in VALIDATE_CASES if x[0] == what)
        assert not pwned, f"{what}: 输入里的命令被执行了"
        assert "PWNED" not in stdout, f"{what}: 坏输入原样回显了 (能借 :: 注入 workflow 命令): {stdout!r}"
        if ok:
            assert rc == 0 and "输入查过了" in stdout and "::error::" not in stdout, f"{what}: 该过, 退出码 {rc}: {stdout!r}"
        else:
            assert rc != 0 and "::error::" in stdout and word in stdout, f"{what}: 该停 (要有「{word}」), 退出码 {rc}: {stdout!r}"
    return (f"输入只经 job 的 env 进 shell、run 里没有表达式; 检查输入是第一步; 原样跑 {len(VALIDATE_CASES)} 种输入"
            "(坏的停、不执行、不回显; 不是 main、13:50-15:00、12-07 15:00 之前的 run、核验没齐的 run 都停)")


# ── §4 ───────────────────────────────────────────────────────────────────────────────────────────
def sec4(c: Ctx) -> str:
    cos = c.checkouts
    assert [s.get("uses") for s in cos] == ["actions/checkout@v4"] * 2, f"两个 checkout (TV 和 aw): {[s.get('uses') for s in cos]}"
    tv, aw = cos
    assert tv.get("with") == {"persist-credentials": False}, f"TV 的 checkout 只有 persist-credentials: false: {tv.get('with')}"
    assert aw.get("with") == {"repository": AW_REPO, "ref": AW_BRANCH, "path": "aw", "fetch-depth": 0,
                              "persist-credentials": False, "token": AW_TOKEN_EXPR}, \
        f"aw 的 checkout: 写死 {AW_REPO} 和默认分支 (ref 不用输入)、fetch-depth 0、不留凭证、token 只许 {AW_TOKEN_EXPR}: {aw.get('with')}"
    assert all(set(s) == {"uses", "with"} for s in cos), "checkout 的键只有 uses / with (不带 if / env / continue-on-error)"
    a, r = c.ancestry, c.runstep
    ia, ir = c.steps.index(a), c.steps.index(r)
    assert c.steps.index(aw) < ia == ir - 1, "核对 aw_sha 那一步在 aw 的 checkout 之后、紧挨在跑脚本之前"
    assert a.get("working-directory") == "aw" and set(a) == {"name", "timeout-minutes", "working-directory", "run"}, \
        f"核对那一步的键只有 name / timeout-minutes / working-directory / run (不带 env、不换 shell): {sorted(a)}"
    assert f'git merge-base --is-ancestor "$IN_AW_SHA" "refs/remotes/origin/{AW_BRANCH}"' in a["run"], \
        "核对的是 aw 默认分支 (checkout 拿下来的 origin 那一份) 的历史"
    for s in c.steps:
        if s is not a:
            assert not re.search(r"\bgit\b", s.get("run") or ""), f"{s.get('name')}: 只有核对那一步动 git"
    for what, sha, ok, rc, stdout, head in ancestry_outcomes(a["run"]):
        if ok:
            assert rc == 0 and head == sha, f"{what}: 该过并切到 {sha[:7]}, 退出码 {rc}, HEAD {head[:7]}: {stdout!r}"
        else:
            assert rc != 0 and "::error::" in stdout, f"{what}: 该停, 退出码 {rc}: {stdout!r}"
            # 没合进默认分支的、不存在的: 一步都没切过去 (还没有脚本的那个是切过去之后才发现, 照样停)
            assert head != sha or what == "默认分支上、还没有脚本的 commit", f"{what}: 不该切到 {sha[:7]}"
    # 原样跑过了再看字面 (反证先撞上面那几种情形)
    assert f'git rev-list --first-parent "refs/remotes/origin/{AW_BRANCH}" | grep -xF -- "$IN_AW_SHA" > /dev/null ||' in a["run"], \
        "还要在默认分支本身那条线上 (first-parent): PR 里的中间 commit 不算"
    return (f"aw 写死 {AW_REPO} + 默认分支、fetch-depth 0、不留凭证; 假 aw 上原样跑: 默认分支那条线上的 (合并 commit 也算) 过、"
            "PR 里的中间 commit / 旁支 / 没有的 / 不是 commit / 没脚本的停")


# ── §5 ───────────────────────────────────────────────────────────────────────────────────────────
def sec5(c: Ctx) -> str:
    r = c.runstep
    assert r.get("working-directory") == "aw", "在 aw 的检出里跑 (脚本按仓库根目录找 deskcore)"
    assert set(r) == {"name", "timeout-minutes", "working-directory", "env", "run"}, f"跑脚本那一步的键: {sorted(r)}"
    assert isinstance(r["timeout-minutes"], int) and r["timeout-minutes"] < c.job["timeout-minutes"]
    lines = [ln.strip() for ln in r["run"].splitlines()]
    assert lines[0] == f'W62="{OUT_ROOT}"', f"输出目录在 $RUNNER_TEMP 下 (不在任何 git 仓库里): {lines[0]}"
    calls = [ln for ln in lines if "phrase_dryrun_run.py" in ln]
    assert calls == [RUN_LINE], f"调脚本那一行原样钉着: {calls}"
    assert 'ARGS=(--out-dir "$W62/out")' in lines and "ARGS+=(--sample 40)" in lines and \
        'ARGS+=(--select-until "$IN_SELECT_UNTIL" --verify-from "$IN_VERIFY_FROM" --verify-until "$IN_VERIFY_UNTIL")' in lines
    words = {"0": None, "2": "参数不对 (退出码 2)", "3": "读库失败 (退出码 3)", "4": "挑词和核验两批碰上了 (退出码 4)"}
    head_smoke, head_run = "### W-62 phrase dry-run · smoke (", "### W-62 phrase dry-run · run ("
    note = "切点不是预先登记的那一组"
    out_dir = []
    for what, rc, stdout, stderr, summ, rec, left, gone, rt, wrote in run_outcomes(
            r["run"], tuple(sorted(r["env"].items())), r["working-directory"], c.steps[-1].get("run", "")):
        _w, extra, want_rc, so, se = next(x for x in RUN_CASES if x[0] == what)
        mode = extra.get("IN_MODE", "smoke")
        first = summ.splitlines()[0] if summ.strip() else ""
        everything = stdout + stderr + summ
        for canary in CANARIES:
            assert canary not in everything, f"{what}: 日志或 Summary 里出现了 {canary!r}"
        assert first.startswith(head_smoke if mode == "smoke" else head_run) and first.endswith(f" · aw {SHA[:7]}"), \
            f"{what}: Summary 第一行要说 {mode} 和 aw 的短 SHA: {first!r}"
        assert rec is not None, f"{what}: 脚本没被调到"
        want_argv = ["--out-dir", f"{rt}/w62-phrase-dryrun/out"] + (
            ["--sample", "40"] if mode == "smoke" else
            ["--select-until", extra.get("IN_SELECT_UNTIL", REGISTERED[0]), "--verify-from",
             extra.get("IN_VERIFY_FROM", REGISTERED[1]), "--verify-until", extra.get("IN_VERIFY_UNTIL", REGISTERED[2])])
        assert rec["argv"] == want_argv, f"{what}: 传给脚本的参数 {rec['argv']}, 要 {want_argv}"
        assert rec["env"] == {"SUPABASE_URL": True, "SUPABASE_SERVICE_ROLE_KEY": True}, f"{what}: 脚本拿到的 env {rec['env']}"
        assert Path(rec["cwd"]).name == "aw", f"{what}: 在 aw 里跑: {rec['cwd']}"
        out_dir.append(rec["argv"][1])
        assert left and gone, f"{what}: 跑完 $RUNNER_TEMP 下的目录在 ({left}), 删输出那一步之后没了 ({gone})"
        assert wrote, f"{what}: 假脚本没把钥匙写进 $RUNNER_TEMP 下的 out (金丝雀没垫上, 「不漏」就没测到)"
        printed = want_rc in (0, 4) and so == report(mode == "smoke", **({"error": "split_violation"} if want_rc == 4 else {}))
        if what in ("smoke 跑完", "run 跑完 (预先登记的切点)", "run 跑完 (改了切点)"):
            assert rc == 0 and "::error::" not in stdout, f"{what}: 该绿, 退出码 {rc}: {stdout!r} {stderr!r}"
        elif want_rc in (2, 3, 4):
            assert rc == want_rc and f"::error::{words[str(want_rc)]}" in stdout and words[str(want_rc)] in summ, \
                f"{what}: 退出码 {want_rc} 要红、带那一行说明: 退出码 {rc}, {stdout!r}"
            if want_rc in (2, 3):
                assert se.strip() in stderr, f"{what}: 脚本 stderr 那一行进日志"
        elif what in CRASHES:
            exc = CRASHES[what]
            assert rc == 1 and f"(退出码 1, 异常 {exc})" in summ and f"::error::脚本没有正常结束 (退出码 1, 异常 {exc})" in stdout, \
                f"{what}: 只打异常类型 ({exc}): {rc} {stdout!r} {summ!r}"
        else:
            assert rc == 1 and "一个字都不打出来" in summ and "```" not in summ, f"{what}: 该红、一个字不打: {rc} {summ!r}"
        if printed:
            assert so in stdout and f"```json\n{so}```" in summ, f"{what}: 报告原样进日志和 Summary 的代码块"
        else:
            assert "```" not in summ and '"runner_rev"' not in stdout, f"{what}: 不该打报告"
        assert (note in summ) == (what == "run 跑完 (改了切点)"), f"{what}: 改了切点才提醒"
    assert all(p.endswith("/w62-phrase-dryrun/out") for p in out_dir)
    return (f"在 aw 里跑, smoke 只加 --sample 40、run 只加三个日子、--out-dir 在 $RUNNER_TEMP 下; 垫假脚本原样跑 {len(RUN_CASES)} 种"
            "(0 绿、2 / 3 / 4 带说明红、崩了只打异常类型、不是全 ASCII 的 JSON 一个字不打, 钥匙、原文、品类代号的钥匙和对照表都不出)")


# ── §6 ───────────────────────────────────────────────────────────────────────────────────────────
def sec6(c: Ctx) -> str:
    seq = [s.get("name") or s.get("uses") for s in c.steps]
    assert seq == STEP_SEQ, f"整个 job 钉成这八步、这个次序 (多一步把输出目录打出来也算): {seq}"
    ir, last_i = c.steps.index(c.runstep), len(c.steps) - 1
    for where, text in walk(c.wf):
        if re.fullmatch(r"\.jobs\.dryrun\.steps\[\d+\]\.name", where):
            continue   # 删输出那一步的名字里有 RUNNER_TEMP
        for ln in text.splitlines():
            if not OUT_WORDS.search(ln):
                continue
            if where == f".jobs.dryrun.steps[{ir}].run":
                assert ln.strip() in W62_LINES, f"跑脚本那一步多了一行碰输出目录 (钥匙和代号对照表在里面): {ln.strip()[:100]!r}"
            else:
                assert where == f".jobs.dryrun.steps[{last_i}].run" and text == CLEANUP, \
                    f"{where} 碰了输出目录 (只许跑脚本那一步钉死的几行和删输出那一行): {ln.strip()[:100]!r}"
    last = c.steps[-1]
    assert re.sub(r"\s+", "", str(last.get("if"))) == "always()" and last.get("run") == CLEANUP, \
        f"最后一步 always() 删 {OUT_ROOT}: {last}"
    assert set(last) == {"name", "if", "timeout-minutes", "run"}
    assert f'W62="{OUT_ROOT}"' in c.runstep["run"], "删的就是跑脚本那一步写的目录"
    uses = [s.get("uses") for s in c.steps if s.get("uses")]
    assert set(uses) == {"actions/checkout@v4", "actions/setup-python@v5"}, f"只用 checkout 和 setup-python (不传 artifact、不用 cache): {uses}"
    sp = c.one("setup-python", lambda s: s.get("uses") == "actions/setup-python@v5")
    assert sp.get("with") == {"python-version": "3.11"} and set(sp) == {"uses", "with"}, f"setup-python 不开 cache: {sp}"
    runs = "\n".join(s.get("run") or "" for s in c.steps)
    for bad in ("GITHUB_ENV", "GITHUB_OUTPUT", "GITHUB_PATH", "git push", "git commit", "eval ", "curl ", "upload-artifact",
                "actions/cache", "set -x"):
        assert bad not in runs, f"run 里出现了 {bad}"
    for where, text in walk(c.wf):
        assert "write-phrases" not in text and "write_phrases" not in text, f"{where} 有 --write-phrases (挑出来的说法是客户稿原文)"
    return ("八步钉死; 输出目录只在钉死的几行里碰; 最后一步 always() 删它; 只有 checkout / setup-python, 不传 artifact、不用 cache、"
            "不写 GITHUB_ENV、不 push; 没有 --write-phrases")


# ── §7 ───────────────────────────────────────────────────────────────────────────────────────────
def sec7(c: Ctx) -> str:
    inst = c.install
    assert inst.get("run") == "pip install -r scripts/requirements-phrase-dryrun.txt", f"装的是那份小清单: {inst.get('run')}"
    assert set(inst) == {"name", "timeout-minutes", "run"}, f"装依赖那一步的键只有 name / timeout-minutes / run: {sorted(inst)}"
    assert "working-directory" not in inst and c.steps.index(inst) < c.steps.index(c.runstep) and \
        c.steps.index(c.checkouts[0]) < c.steps.index(inst), "装依赖在 TV 的 checkout 之后、跑脚本之前"
    lines = [ln.strip() for ln in c.req.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    pins = {}
    for ln in lines:
        m = re.fullmatch(r"([A-Za-z0-9_.-]+)==([0-9][0-9A-Za-z.]*)", ln)
        assert m, f"每一行都钉死成 名字==版本: {ln!r}"
        pins[m.group(1).lower()] = m.group(2)
    assert "requests" in pins, "要有 requests (aw 的脚本除了标准库和 deskcore 只用它)"
    lock = lock_versions(LOCK.read_text(encoding="utf-8"))
    for name, ver in pins.items():
        assert lock.get(name) == ver, f"{name}=={ver} 和夜跑的 requirements.lock ({lock.get(name)}) 不一样: 两边一起改"
    return f"装 {len(pins)} 个、都钉死、和夜跑的 lock 一样 (requests {pins['requests']})"


# ── §8 ───────────────────────────────────────────────────────────────────────────────────────────
def sec8(c: Ctx) -> str:
    risks = RISKS.read_text(encoding="utf-8")
    sec = re.search(r"### R-032 .*?(?=\n### R-|\Z)", risks, re.S)
    assert sec, "RISKS.md 里找不到 R-032"
    row = next((ln for ln in sec.group(0).splitlines() if ln.startswith("| `SUPABASE_SERVICE_ROLE_KEY`")), "")
    assert re.search(r"(?<![\w-])phrase-dryrun(?![\w-])", row.split("|")[2] if row else ""), \
        "R-032 矩阵里 service_role 那一行的 TV Actions 格要写 phrase-dryrun"
    aw_row = next((ln for ln in sec.group(0).splitlines() if ln.startswith(f"| `{AW_TOKEN}`")), "")
    assert re.search(r"(?<![\w-])phrase-dryrun(?![\w-])", aw_row.split("|")[2] if aw_row else ""), \
        f"R-032 矩阵里要有 {AW_TOKEN} 那一行, TV Actions 格写 phrase-dryrun"
    ci = CI.read_text(encoding="utf-8")
    # 编译那一步: D-234 起是 compileall 整个 scripts 目录 (手写清单的老写法也认, 只要它在)
    comp = next((ln.split() for ln in ci.splitlines() if ln.strip().startswith("run: python -m compileall ")), [])
    compiled = "scripts" in comp or "scripts/check_phrase_dryrun_workflow.py \\" in ci
    assert "run: python check_phrase_dryrun_workflow.py" in ci and compiled, \
        "ci.yml 的 python job 要跑这个守卫、编译那一步要编译到它 (compileall 整个 scripts 目录)"
    head = c.raw.split("\nname:", 1)[0]
    for needle in ("scripts/phrase_dryrun_run.py", "aw#185", "scripts/check_phrase_dryrun_workflow.py", "没有生产库的钥匙",
                   "first-parent", "PR 里的中间 commit 不算", "squash 合并",
                   "不加新 secret", AW_BRANCH, "只出计数", "不是读数", "--select-until 2026-10-01 --verify-from 2026-10-01 "
                   "--verify-until 2026-12-07", "2026-12-07 15:00 UTC", "14:00 UTC 的 tv-sync", "13:50-15:00 UTC",
                   "--sample 40", "--write-phrases", "退出码: 0", "2 参数不对", "3 读库失败", "4 挑词和核验两批碰上了",
                   AW_TOKEN, "Contents: Read-only", "没配时退回本仓自带的 github.token", "S-25"):
        assert needle in head, f"文件头注释里没写 {needle}"
    return (f"R-032 service_role 和 {AW_TOKEN} 两行都写了 phrase-dryrun; ci.yml 接了这个守卫; 文件头写了为什么在 TV、只跑合了的、"
            "只出计数、什么时候点、smoke 不是读数、令牌可选只读、没配时退回")


SECTIONS = [(1, sec1), (2, sec2), (3, sec3), (4, sec4), (5, sec5), (6, sec6), (7, sec7), (8, sec8)]


def check(raw: str, req: str) -> tuple[list[str], list[str]]:
    """回 (不过的, 过了的那几节的一句话)。"""
    try:
        c = Ctx(raw, req)
    except Exception as e:  # noqa: BLE001 — 读不了 / 结构不对都算红
        return [f"§0 workflow 读不了: {type(e).__name__}: {e}"], []
    fails, oks = [], []
    for n, fn in SECTIONS:
        try:
            oks.append(f"§{n} {fn(c)}")
        except AssertionError as e:
            fails.append(f"§{n} {e}")
        except Exception as e:  # noqa: BLE001
            fails.append(f"§{n} {type(e).__name__}: {e}")
    return fails, oks


# ── 反证: 改坏一处, 那一节必须红 ────────────────────────────────────────────────────────────────────
STEP_INSTALL = '      - name: "装依赖 (只有 requests, 版本和夜跑的 lock 一样)"\n        timeout-minutes: 5\n'
ANCESTRY_HEAD = '      - name: "核对 aw_sha 已经合进 aw 的默认分支, 再切过去"\n        timeout-minutes: 2\n'
RUN_HEAD = '      - name: "跑 phrase_dryrun_run.py (只读; 只出计数)"\n        timeout-minutes: 10\n'
VALIDATE_HEAD = '      - name: "检查输入 (在任何 checkout 之前; 不对就停)"\n        timeout-minutes: 1\n'
CLEANUP_NOTE = "      # 品类代号的钥匙和对照表只在这次运行里用"
PRINTED = '          if [ "$ok" = true ]; then cat "$W62/stdout.json"; fi\n'
FIRST_PARENT = f'git rev-list --first-parent "refs/remotes/origin/{AW_BRANCH}" | grep -xF -- "$IN_AW_SHA" > /dev/null ||'
EXC_PICK = ("awk '/^Traceback \\(most recent call last\\):$/ {h = \"\"; t = 1; next} t && h == \"\" && /^[^ ]/ {h = $0} END {print h}' "
            "\"$W62/stderr.txt\" | grep -oE '^[A-Za-z_][A-Za-z0-9_.]*(Error|Exception|Exit|Interrupt|Timeout)(:|$)'")
AW_TOKEN_LINE = f"          token: {AW_TOKEN_EXPR}\n"
SRV_LINE = "          SUPABASE_SERVICE_ROLE_KEY: ${{ secrets.SUPABASE_SERVICE_ROLE_KEY }}\n"
TV_CO = "      - uses: actions/checkout@v4\n        with:\n          persist-credentials: false\n      - uses: actions/setup-python@v5\n"
MUTATIONS = [
    # (说明, 改哪份, 原文, 改成, 原文出现几次 (写死的数), 该红的那一节)
    ("加一个定时", "wf", "on:\n  workflow_dispatch:\n", "on:\n  schedule:\n    - cron: '17 9 * * *'\n  workflow_dispatch:\n", 1, 1),
    ("加一个 --write-phrases 输入", "wf", "      select_until:\n",
     "      write_phrases:\n        description: \"x\"\n        type: boolean\n        default: false\n      select_until:\n", 1, 1),
    ("核验截止的缺省改成 12-14", "wf", 'default: "2026-12-07"', 'default: "2026-12-14"', 1, 1),
    ("aw_sha 不必填", "wf", "        required: true\n        type: string\n      mode:",
     "        required: false\n        type: string\n      mode:", 1, 1),
    ("mode 缺省改成 run", "wf", "        default: smoke\n", "        default: run\n", 1, 1),
    ("workflow 改名", "wf", "name: W-62 phrase dry-run\n", "name: W62 dry run\n", 1, 1),
    ("secret 挪到 job 的 env", "wf", "      IN_VERIFY_UNTIL: ${{ inputs.verify_until }}\n",
     "      IN_VERIFY_UNTIL: ${{ inputs.verify_until }}\n      SUPABASE_SERVICE_ROLE_KEY: ${{ secrets.SUPABASE_SERVICE_ROLE_KEY }}\n", 1, 2),
    ("权限放宽成 contents: write", "wf", "    permissions:\n      contents: read\n", "    permissions:\n      contents: write\n", 1, 2),
    ("多用一把新 secret", "wf", SRV_LINE, SRV_LINE + "          PROBE: ${{ secrets.CI_PROBE_NEW_KEY }}\n", 1, 2),
    ("concurrency 和闸二共用一个组", "wf", "  group: phrase-dryrun\n", "  group: gate2-run\n", 1, 2),
    ("job 时限放到 360", "wf", "    timeout-minutes: 20\n", "    timeout-minutes: 360\n", 1, 2),
    ("job 出错也算过", "wf", "    timeout-minutes: 20\n", "    timeout-minutes: 20\n    continue-on-error: true\n", 1, 2),
    ("job 用 defaults 换 shell", "wf", "    timeout-minutes: 20\n",
     "    timeout-minutes: 20\n    defaults:\n      run:\n        shell: bash -x {0}\n", 1, 2),
    ("装依赖那一步也拿到 secret", "wf", STEP_INSTALL, STEP_INSTALL + "        env:\n          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}\n", 1, 2),
    # 检出 aw 的令牌 (S-25): 只许 AW_TOKEN_EXPR 那一种写法、只在检出 aw 那一步; 下面每一种改法都要红
    ("aw 的 checkout 改用 secrets.GITHUB_TOKEN", "wf", AW_TOKEN_LINE, "          token: ${{ secrets.GITHUB_TOKEN }}\n", 1, 2),
    ("检出 aw 的令牌不退回 (没配 AW_READ_TOKEN 就是空的, 检出会红)", "wf", AW_TOKEN_LINE,
     "          token: ${{ secrets.AW_READ_TOKEN }}\n", 1, 2),
    ("检出 aw 只写 github.token (不取 AW_READ_TOKEN)", "wf", AW_TOKEN_LINE, "          token: ${{ github.token }}\n", 1, 2),
    ("退回的次序反了", "wf", AW_TOKEN_LINE, "          token: ${{ github.token || secrets.AW_READ_TOKEN }}\n", 1, 2),
    ("换成写权限的那把", "wf", AW_TOKEN_LINE, "          token: ${{ secrets.AW_WRITE_TOKEN || github.token }}\n", 1, 2),
    ("退回换成 secrets.GITHUB_TOKEN", "wf", AW_TOKEN_LINE,
     "          token: ${{ secrets.AW_READ_TOKEN || secrets.GITHUB_TOKEN }}\n", 1, 2),
    ("检出 aw 多带一把 ssh-key", "wf", AW_TOKEN_LINE, AW_TOKEN_LINE + "          ssh-key: ${{ secrets.AW_DEPLOY_KEY }}\n", 1, 2),
    ("AW_READ_TOKEN 写在跑脚本那一步的 env", "wf", SRV_LINE, SRV_LINE + "          AW_READ_TOKEN: ${{ secrets.AW_READ_TOKEN }}\n", 1, 2),
    ("github.token 另给跑脚本那一步", "wf", SRV_LINE, SRV_LINE + "          GH_TOKEN: ${{ github.token }}\n", 1, 2),
    ("AW_READ_TOKEN 挪到 job 的 env", "wf", "      IN_VERIFY_UNTIL: ${{ inputs.verify_until }}\n",
     "      IN_VERIFY_UNTIL: ${{ inputs.verify_until }}\n      AW_READ_TOKEN: ${{ secrets.AW_READ_TOKEN }}\n", 1, 2),
    ("TV 的 checkout 也带令牌", "wf", TV_CO, TV_CO.replace("persist-credentials: false\n", "persist-credentials: false\n" + AW_TOKEN_LINE),
     1, 2),
    ("装依赖那一步拿到令牌", "wf", STEP_INSTALL, STEP_INSTALL + "        env:\n          GH_TOKEN: ${{ secrets.AW_READ_TOKEN }}\n", 1, 2),
    ("核对那一步拿到令牌 (git 能拿它再 fetch)", "wf", ANCESTRY_HEAD,
     ANCESTRY_HEAD + "        env:\n          GH_TOKEN: " + AW_TOKEN_EXPR + "\n", 1, 2),
    ("令牌拼进核对那一步的 run", "wf", '          git checkout --quiet --detach "$IN_AW_SHA"\n',
     '          git -c http.extraheader="AUTHORIZATION: bearer ${{ secrets.AW_READ_TOKEN }}" fetch -q origin\n'
     '          git checkout --quiet --detach "$IN_AW_SHA"\n', 1, 3),
    ("secret 在跑脚本那一步换了名字", "wf", "          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}\n",
     "          SB_URL: ${{ secrets.SUPABASE_URL }}\n", 1, 2),
    ("输入直接拼进 run", "wf", 'echo "输入查过了: mode=$IN_MODE, aw ${IN_AW_SHA:0:7}"',
     'echo "输入查过了: mode=${{ inputs.mode }}, aw ${IN_AW_SHA:0:7}"', 1, 3),
    ("输入改从 github.event.inputs 取", "wf", "      IN_MODE: ${{ inputs.mode }}\n", "      IN_MODE: ${{ github.event.inputs.mode }}\n", 1, 3),
    ("SHA 的正则放宽", "wf", "SHA_RE='^[0-9a-f]{40}$'", "SHA_RE='^[0-9a-fA-F]{7,40}$'", 1, 3),
    ("SHA 的正则不锚尾", "wf", "SHA_RE='^[0-9a-f]{40}$'", "SHA_RE='^[0-9a-f]{40}'", 1, 3),
    ("不查是不是 main", "wf",
     '          [ "$GITHUB_REF" = "refs/heads/main" ] || { echo "::error::只从 main 点 (合进 main 的这份 workflow 才算审过), 这次是 $GITHUB_REF"; exit 1; }\n',
     "", 1, 3),
    ("tv-sync 那段只挡到 14:00", "wf", '[ "$hm" -lt 1500 ]', '[ "$hm" -lt 1400 ]', 1, 3),
    ("12-07 15:00 之前也许 run", "wf", "date -u -d '2026-12-07 15:00' +%s", "date -u -d '2026-12-01 15:00' +%s", 1, 3),
    ("不等核验那批齐", "wf", '"$(date -u -d "$IN_VERIFY_UNTIL 15:00" +%s)"', '"$(date -u -d "$IN_VERIFY_UNTIL" +%s)"', 1, 3),
    ("mode 什么都收", "wf", 'case "$IN_MODE" in smoke|run) ;;', 'case "$IN_MODE" in *) ;;', 1, 3),
    ("日子只看 date 认不认", "wf", 'if ! [[ "$d" =~ $DAY_RE ]] || ! date', "if ! date", 1, 3),
    ("坏的 aw_sha 原样回显", "wf", 'echo "::error::aw_sha 要是', 'echo "::error::收到 $IN_AW_SHA; aw_sha 要是', 1, 3),
    ("checkout 挪到检查输入之前", "wf", '    steps:\n      - name: "检查输入',
     '    steps:\n      - uses: actions/checkout@v4\n        with:\n          persist-credentials: false\n      - name: "检查输入', 1, 3),
    ("核对那一步出错也往下走", "wf", ANCESTRY_HEAD, ANCESTRY_HEAD + "        continue-on-error: true\n", 1, 3),
    ("检查输入那一步换成 bash +e", "wf", VALIDATE_HEAD, VALIDATE_HEAD + "        shell: bash +e {0}\n", 1, 3),
    ("aw 的 ref 用输入", "wf", f"          ref: {AW_BRANCH}\n", "          ref: ${{ inputs.aw_sha }}\n", 1, 4),
    ("aw 换了仓库", "wf", f"          repository: {AW_REPO}\n", "          repository: someone-else/autowriter\n", 1, 4),
    ("aw 浅克隆", "wf", "          fetch-depth: 0\n", "          fetch-depth: 1\n", 1, 4),
    ("aw 的 checkout 留凭证", "wf", "          fetch-depth: 0\n          persist-credentials: false\n",
     "          fetch-depth: 0\n          persist-credentials: true\n", 1, 4),
    ("TV 的 checkout 留凭证", "wf", "      - uses: actions/checkout@v4\n        with:\n          persist-credentials: false\n      - uses: actions/setup-python@v5\n",
     "      - uses: actions/checkout@v4\n      - uses: actions/setup-python@v5\n", 1, 4),
    ("不核对祖先", "wf", f'git merge-base --is-ancestor "$IN_AW_SHA" "refs/remotes/origin/{AW_BRANCH}" ||', "true ||", 1, 4),
    ("不查是不是默认分支那条线上的 (PR 里的中间 commit 也过)", "wf", FIRST_PARENT, "true ||", 1, 4),
    ("那条线换成整个历史 (去掉 --first-parent)", "wf", "git rev-list --first-parent ", "git rev-list ", 1, 4),
    ("核对那一步换成 bash +e", "wf", ANCESTRY_HEAD, ANCESTRY_HEAD + "        shell: bash +e {0}\n", 1, 4),
    ("核对的是 origin/HEAD", "wf", f'"refs/remotes/origin/{AW_BRANCH}" ||', '"refs/remotes/origin/HEAD" ||', 1, 4),
    ("不切到 aw_sha", "wf", '          git checkout --quiet --detach "$IN_AW_SHA"\n', "", 1, 4),
    ("不查脚本在不在", "wf", "          [ -f scripts/phrase_dryrun_run.py ] || {", "          true || {", 1, 4),
    ("核对之后又切了一次", "wf", RUN_HEAD,
     '      - name: "x"\n        working-directory: aw\n        run: git checkout --quiet refs/remotes/origin/side\n' + RUN_HEAD, 1, 4),
    ("加上 --write-phrases", "wf", 'ARGS=(--out-dir "$W62/out")', 'ARGS=(--out-dir "$W62/out" --write-phrases)', 1, 5),
    ("输出目录挪进仓库", "wf", f'W62="{OUT_ROOT}"', 'W62="$GITHUB_WORKSPACE/w62-phrase-dryrun"', 1, 5),
    ("冒烟改成 400 篇", "wf", "ARGS+=(--sample 40)", "ARGS+=(--sample 400)", 1, 5),
    ("非 0 也不红", "wf", 'then echo "::error::$HINT"; exit "$rc"; fi', 'then echo "::error::$HINT"; fi', 1, 5),
    ("stderr 什么时候都打", "wf", 'case "$rc" in 2|3) cat "$W62/stderr.txt" >&2;; esac', 'cat "$W62/stderr.txt" >&2', 1, 5),
    ("不查 ASCII", "wf", "if t.isascii() and t.strip() else None", "if t.strip() else None", 1, 5),
    ("不查 smoke 标记", "wf", 'r.get("smoke") is (sys.argv[2] == "smoke")', "True", 1, 5),
    ("报告不管查没查过都打", "wf", '          if [ "$ok" = true ]; then cat "$W62/stdout.json"; fi\n',
     '          cat "$W62/stdout.json"\n', 1, 5),
    ("退出码 3 的说明写错", "wf", '3) HINT="读库失败', '3) HINT="出错了', 1, 5),
    ("Summary 第一行不带 SHA", "wf", 'echo "### $HEAD"', 'echo "### W-62 phrase dry-run"', 1, 5),
    ("跑脚本那一步把代号对照表打进日志", "wf", PRINTED, PRINTED + '          cat "$W62"/out/categories-*.json 2> /dev/null || true\n', 1, 5),
    ("跑脚本那一步把钥匙写进 Summary", "wf", PRINTED,
     PRINTED + '          cat "$W62"/out/category-key >> "$GITHUB_STEP_SUMMARY" 2> /dev/null || true\n', 1, 5),
    ("跑脚本那一步借 ARGS 打代号对照表 (不提 W62)", "wf", PRINTED,
     PRINTED + '          cat "${ARGS[1]}"/categories-*.json 2> /dev/null || true\n', 1, 5),
    ("崩了打 stderr 最后一行的头一个词 (改之前的写法)", "wf", EXC_PICK,
     "tail -n 1 \"$W62/stderr.txt\" | grep -oE '^[A-Za-z_][A-Za-z0-9_.]*'", 1, 5),
    ("崩了的异常名不看像不像异常", "wf", "(Error|Exception|Exit|Interrupt|Timeout)(:|$)'", "(:|$)'", 1, 5),
    ("崩了取最后一段 Traceback 之后的最后一行", "wf", 't && h == "" && /^[^ ]/ {h = $0}', 't && /^[^ ]/ {h = $0}', 1, 5),
    ("不在 aw 里跑", "wf", RUN_HEAD + "        working-directory: aw\n", RUN_HEAD, 1, 5),
    ("删输出不是 always()", "wf", "        if: always()\n", "", 1, 6),
    ("删错了目录", "wf", f"run: {CLEANUP}", 'run: rm -rf "$RUNNER_TEMP/w62"', 1, 6),
    ("多一步把代号对照表打出来", "wf", CLEANUP_NOTE,
     '      - name: "看一眼"\n        run: cat "$RUNNER_TEMP"/w62-phrase-dryrun/out/categories-*.json\n' + CLEANUP_NOTE, 1, 6),
    ("多一步 ls 输出目录", "wf", CLEANUP_NOTE, '      - name: "看一眼"\n        run: ls -la "$RUNNER_TEMP/w62-phrase-dryrun/out"\n' + CLEANUP_NOTE, 1, 6),
    ("跑脚本那一步多一行 ls 输出目录", "wf", PRINTED, PRINTED + '          ls -la "$W62/out"\n', 1, 6),
    ("删输出那一步改成先 cat 再删", "wf", f"        run: {CLEANUP}\n",
     f'        run: |\n          cat "$RUNNER_TEMP"/w62-phrase-dryrun/out/* || true\n          {CLEANUP}\n', 1, 6),
    ("setup-python 开 cache", "wf", '          python-version: "3.11"\n', '          python-version: "3.11"\n          cache: pip\n', 1, 6),
    ("传 artifact", "wf", f"        run: {CLEANUP}\n",
     f"        run: {CLEANUP}\n      - uses: actions/upload-artifact@v4\n        with:\n          name: x\n          path: x\n", 1, 6),
    ("往 GITHUB_ENV 写", "wf", '          echo "输入查过了:', '          echo "MODE=$IN_MODE" >> "$GITHUB_ENV"\n          echo "输入查过了:', 1, 6),
    ("改装夜跑的整份 lock", "wf", "run: pip install -r scripts/requirements-phrase-dryrun.txt",
     "run: pip install -r scripts/requirements.lock", 1, 7),
    ("装依赖那一步换 shell", "wf", STEP_INSTALL, STEP_INSTALL + "        shell: sh {0}\n", 1, 7),
    ("requests 不钉死", "req", "requests==2.34.2\n", "requests>=2.31\n", 1, 7),
    ("urllib3 和 lock 不一样", "req", "urllib3==2.7.0\n", "urllib3==2.6.0\n", 1, 7),
    ("清单里没有 requests", "req", "requests==2.34.2\n", "", 1, 7),
    ("文件头不说 smoke 不是读数", "wf", "数不是读数, 过没过线没人看", "数仅供参考", 1, 8),
    ("文件头不说什么时候点", "wf", "# 什么时候点: run 在 2026-12-07 15:00 UTC 之后", "# 什么时候点: run 在 12-07 之后", 1, 8),
    ("文件头不说 PR 里的中间 commit 不算", "wf", "PR 里的中间 commit 不算: ", "", 1, 8),
    ("文件头不说令牌没配时退回", "wf", "没配时退回本仓自带的 github.token", "没配时另想办法", 1, 8),
]


def selftest(raw: str, req: str) -> int:
    base, _ = check(raw, req)
    if base:
        print("❌ selftest: 本仓本身就不过, 先修本仓:\n  " + "\n  ".join(base))
        return 1
    bad = 0
    for what, target, old, new, n, want in MUTATIONS:
        src = raw if target == "wf" else req
        got_n = src.count(old)
        if got_n != n:
            print(f"  ❌ 反证「{what}」的原文在 {target} 里出现 {got_n} 次, 要 {n} 次: 原文改了就把反证一起改")
            bad += 1
            continue
        mut = src.replace(old, new)
        fails, _ = check(mut, req) if target == "wf" else check(raw, mut)
        if any(f.startswith(f"§{want} ") for f in fails):
            print(f"  ✓ 反证红了: {what} (§{want})")
        else:
            print(f"  ❌ 反证没红: {what} (要 §{want}, 实际 {fails or '全过'})")
            bad += 1
    if bad:
        print(f"❌ selftest: {bad} 条反证没红")
        return 1
    print(f"✅ phrase-dryrun selftest: {len(MUTATIONS)} 条反证都红了")
    return 0


def main(argv: list[str]) -> int:
    raw = WF.read_text(encoding="utf-8")
    req = REQ.read_text(encoding="utf-8")
    if "--selftest" not in argv:
        fails, oks = check(raw, req)
        for line in oks:
            print(f"  {line} ✓")
        for f in fails:
            print(f"  ❌ {f}")
        if fails:
            print(f"❌ check_phrase_dryrun_workflow: {len(fails)} 节不过")
            return 1
        print(f"check_phrase_dryrun_workflow: {len(SECTIONS)} 节全过")
    return selftest(raw, req)   # 反证每次都跑 (CI 只调一行)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
