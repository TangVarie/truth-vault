#!/usr/bin/env python3
"""多图帖封面比对 (I-36 / I-37, D-187; scripts/cover_match.py + .github/workflows/cover-match.yml) 的守卫。
不连库、不联网: 图全是 Pillow 现画的合成图, 库和飞书换成假的; workflow 的 bash 原样抠出来跑, 钥匙和地址都是合成的金丝雀。

  §1 比法 (真算法, 合成图): 认对 (first)、划到第 2 张 (other)、认错 (no_page)、拉不开 (ambiguous)、左右翻转不过门槛、低纹理不比、
     截图就是图本身 (self_copy; 手机屏比例的另记)、数据页角上的小图 (thumb 一档)、EXIF 方向、HEIC、只露一半的靠 ORB 兜底
     (兜底关了就不认)、没有封面的数据页不认
  §2 判一张截图、一篇帖 (纯函数): 大图一档先判, 判不出才小图、再 ORB; 过了门槛还要拉开 0.10; self_copy 只在过了门槛、拉开了的
     时候算; 一篇帖几张截图怎么合; I-37 的两种数; 离门槛多远 (self_copy 那样的截图不算)
  §3 门槛和校准的关: 第二高分 + 0.05 (满 300 对) / 最高分 + 0.05 (不满) / 下限 0.80 / 高过 0.95 判不了 / 一对没有判不了; 每个项目
     自己那一组 (超过 1 对或超过 2%); 「应该对上」挨着门槛的超过一成; 兜底在反例上过了门槛就不用兜底; 单图帖 35 篇一篇没中才砍、
     34 篇不砍
  §4 判定的关: 第一个附件是封面的边界 (20/20、24/25、29/30、55/60 过, 19/20、27/30、45/50 不过; 上界 < 0.50; 不到 20 篇);
     多图帖对上比例那道关 (a); 同篇第二名那道关 (b: 超过 2% 才提, 提过 0.95 判不了); 判定那一趟自己配的反例 (neg_drift);
     I-37 的边界; 三种停法 (判出来 60 / 抽满 150 / 头 30 篇一篇没对上)
  §5 「校准结果」一行: 出了能原样读回; 改一个数、校验码不对、门槛在 0.80–0.95 之外、合计对不上、格式不对、塞了命令和换行 → calib_bad;
     空的 → calib_missing
  §6 整趟 (假库、假飞书、假分数, 走 main()): 校准: 同账号的对子单独数、不定门槛; 单图帖少的不砍、35 篇没中的砍; LNKT 一个文件都
     不下载; 判定: verdict 没有这一行 / 抄错了 → 什么都不读、不下载、退出码 0; 砍掉的项目不下载; 三种停法、四种结论、两道关、
     同篇第二名把门槛提上去; I-37; 自检没过 → 退出码 5、什么都不判; 飞书开头就拒 → 4; 读库出错 → 3 (不带报错正文); 参数不对 → 2;
     输出是全 ASCII 的 JSON, 里面没有 note_id、file_token、文件名、链接、account_id、正文指纹
  §7 真图走一遍 (真解图、真比、真自检, 假库和假飞书): 校准 → 抄「校准结果」→ 判定; 输出里没有客户材料
  §8 只读、不调模型: 脚本里没有写库的动词、只 select 两个名字、没有调模型的代码和钥匙、不往盘上写
  §9 workflow: 只有手动触发 (没有定时); 输入、权限、并发、时限; secret 正好是夜跑的四把、只给跑脚本那一步 (没有模型的钥匙);
     输入只经 env, 第一步 (在任何 checkout 之前) 原样跑一遍各种输入; 跑脚本那一步垫假脚本原样跑 (校准结果那一行、calib 原样交给脚本
     不展开、各退出码、崩了只打异常类型、输出不对一个字不打、钥匙和 stderr 不出); 六步钉死、always() 删输出、不传 artifact、不用 cache
  §10 依赖: requirements-cover-match.txt = 首图那份 + 钉死的 opencv-python-headless 和 numpy; 夜跑的 lock 不动
  §11 登记: RISKS.md R-032 (service_role 和飞书两行写了 cover-match、轮换写 12 个 workflow)、ci.yml 跑这个守卫、py_compile 带上
     两个文件、docs/36 有「怎么跑」那一节、workflow 文件头写了要紧的几句

反证 (每次都跑; --selftest 只跑反证): 把脚本、workflow、依赖文件改坏几十处, 每一处都要在它那一节变红 (§1 / §7 慢, 反证不重跑它们)。
跑法: cd scripts && python check_cover_match.py
"""
from __future__ import annotations

import contextlib
import functools
import hashlib
import importlib.util
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import yaml

LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
SCRIPT = HERE / "cover_match.py"
WF = ROOT / ".github" / "workflows" / "cover-match.yml"
REQ = HERE / "requirements-cover-match.txt"
LOCK = HERE / "requirements.lock"
RISKS = ROOT / "RISKS.md"
CI = ROOT / ".github" / "workflows" / "ci.yml"
DOC = ROOT / "docs" / "36-cover-match.md"

NAME = "Cover match (manual · counts only)"
SECRETS = {"SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "FEISHU_APP_ID", "FEISHU_APP_SECRET"}
IN_ENV = {"IN_STEP": "${{ inputs.step }}", "IN_PROJECTS": "${{ inputs.projects }}", "IN_MAX_POSTS": "${{ inputs.max_posts }}",
          "IN_CALIB": "${{ inputs.calib }}"}
RUN_ENV = {k: "${{ secrets.%s }}" % k for k in sorted(SECRETS)}
OUT_ROOT = "$RUNNER_TEMP/cover-match"
RUN_LINE = 'python cover_match.py "${ARGS[@]}" > "$CM/report.json" 2> "$CM/stderr.txt" || rc=$?'
CLEANUP = 'rm -rf "$RUNNER_TEMP/cover-match"'
STEP_SEQ = ["检查输入 (在任何 checkout 之前; 不对就停)", "actions/checkout@v4", "actions/setup-python@v5",
            "装依赖 (夜跑的 lock + 首图的两个图片库 + OpenCV / numpy, 版本都钉死)", "跑 cover_match.py (只读; 只出计数)",
            "删掉 RUNNER_TEMP 里的输出"]
INSTALL = "pip install -r scripts/requirements.lock -r scripts/requirements-cover-match.txt"
OUT_WORDS = re.compile(r"\$CM\b|RUNNER_TEMP|cover-match/")
CM_LINES = (
    f'CM="{OUT_ROOT}"',
    'mkdir -p "$CM"',
    'chmod 700 "$CM"',
    RUN_LINE,
    r"""if CAL=$(python -c 'import json, re, sys; t = open(sys.argv[1], "rb").read(); r = json.loads(t) if t.isascii() and t.strip() else None; ok = isinstance(r, dict) and r.get("tool") == "cover-match" and r.get("step") == sys.argv[2]; c = r.get("calib_line") if ok else None; ok = ok and (c is None or (sys.argv[2] == "calibrate" and isinstance(c, str) and re.fullmatch(r"cm1;[A-Za-z0-9_.,:;/=]{1,4000}", c) is not None)); sys.exit(0 if ok and print(c or "") is None else 1)' "$CM/report.json" "$IN_STEP" 2> /dev/null); then""",
    r"""*) EXC=$(awk '/^Traceback \(most recent call last\):$/ {h = ""; t = 1; next} t && h == "" && /^[^ ]/ {h = $0} END {print h}' "$CM/stderr.txt" | grep -oE '^[A-Za-z_][A-Za-z0-9_.]*(Error|Exception|Exit|Interrupt|Timeout)(:|$)' | tr -d ':' || true)""",
    'if [ "$ok" = true ]; then cat "$CM/report.json"; fi',
    """if [ "$ok" = true ]; then echo '```json'; cat "$CM/report.json"; echo '```'; fi""",
)
MODEL_WORDS = ("ANTHROPIC", "anthropic", "call_claude", "relay_failover", "RELAY_FORCE", "MOONSHOT", "OPENAI", "openai",
               "annotate_essence_pass", "model_prices", "TIERS[\"cheap\"]", "FI.TIERS")

# 合成的金丝雀: 哪一个出现在日志 / Summary / 报告里都算漏
URL_CANARY = "https://canary-ref.supabase.example"
KEY_CANARY = "sb_secret_" + "CANARYKEYVALUE0123456789"   # 拆开写, 源码里没有长得像钥匙的整串
FEISHU_CANARY = "CANARYFEISHUSECRET0123"
TEXT_CANARY = "CANARY_POST_TEXT_0123"
CANARY = "CANARY"                                       # 假库里的 note_id / file_token / 文件名 / 链接 / account_id / 指纹都带它


def _load(src: str, tag: str):
    """从一段源码载入 cover_match (反证用改坏的源码)。"""
    d = Path(tempfile.mkdtemp(prefix="cmmut"))
    p = d / "cover_match.py"
    p.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"cover_match_{tag}", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    shutil.rmtree(d, ignore_errors=True)
    return mod


# ════════════════════════════════════════════════════════════════════
# 合成图 (Pillow 现画; 没有一张生产的图)
# ════════════════════════════════════════════════════════════════════
def scene(seed: int, variant: int = 0, size=(600, 800), flat: bool = False):
    from PIL import Image, ImageDraw, ImageFilter
    rs, rv = random.Random(seed), random.Random(seed * 1000 + variant)
    w, h = size
    if flat:
        im = Image.linear_gradient("L").resize(size).convert("RGB")
        return im
    im = Image.new("RGB", size, tuple(rs.randint(80, 220) for _ in range(3)))
    d = ImageDraw.Draw(im)
    for _ in range(50):
        x, y, r = rs.randint(-80, w), rs.randint(-80, h), rs.randint(15, 120)
        col = tuple(rs.randint(30, 240) for _ in range(3))
        if rs.random() < 0.5:
            d.ellipse([x, y, x + r, y + r * rs.uniform(0.5, 1.5)], fill=col)
        else:
            d.rectangle([x, y, x + r * rs.uniform(0.3, 2), y + r * 0.4], fill=col)
    im = im.filter(ImageFilter.GaussianBlur(2))
    d = ImageDraw.Draw(im)
    bx, by = int(w * (0.35 + 0.25 * rv.uniform(-1, 1))), int(h * (0.3 + 0.1 * rv.uniform(-1, 1)))
    bs = rv.uniform(0.8, 1.2)
    bw, bh = int(w * 0.25 * bs), int(h * 0.45 * bs)
    pc = tuple(rs.randint(0, 255) for _ in range(3))
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=int(bw * 0.2), fill=pc, outline=(20, 20, 20), width=3)
    d.rectangle([bx + 6, by + bh // 3, bx + bw - 6, by + 2 * bh // 3], fill=tuple(255 - c for c in pc))
    for _ in range(8):
        x, y, r = rv.randint(0, w), rv.randint(0, h), rv.randint(8, 45)
        d.ellipse([x, y, x + r, y + r], fill=tuple(rv.randint(0, 255) for _ in range(3)))
    for i in range(3):
        x0, y0 = rv.randint(15, w // 3), int(h * 0.08) + i * 45 + (int(h * 0.7) if rv.random() < 0.5 else 0)
        for k in range(rv.randint(5, 10)):
            d.rectangle([x0 + k * 28, y0, x0 + k * 28 + 22, y0 + 30], fill=(255, 255, 255), outline=(0, 0, 0), width=2)
    return im


def _frame(im):
    w, h = im.size
    if h / w > 4 / 3:
        fh = int(w * 4 / 3)
        return im.crop((0, (h - fh) // 2, w, (h - fh) // 2 + fh))
    if h / w < 3 / 4:
        fw = int(h * 4 / 3)
        return im.crop(((w - fw) // 2, 0, (w - fw) // 2 + fw, h))
    return im


def phone(seed: int, W=720, H=1560):
    from PIL import Image, ImageDraw
    page = Image.new("RGB", (W, H), (250, 250, 250))
    d = ImageDraw.Draw(page)
    d.rectangle([20, 18, 80, 36], fill=(30, 30, 30))
    d.ellipse([20, 70, 80, 130], fill=(random.Random(seed).randint(0, 255), 120, 160))
    d.rectangle([100, 90, 280, 115], fill=(30, 30, 30))
    d.rounded_rectangle([W - 150, 80, W - 25, 125], radius=20, outline=(255, 40, 60), width=3)
    return page, d


def detail(att, seed: int, flip=False, W=720, H=1560):
    from PIL import Image
    page, d = phone(seed, W, H)
    fr = _frame(att)
    fh = int(W * fr.size[1] / fr.size[0])
    fr = fr.resize((W, fh), Image.LANCZOS)
    if flip:
        fr = fr.transpose(Image.FLIP_LEFT_RIGHT)
    page.paste(fr, (0, 160))
    y = 160 + fh + 40
    k = 0
    while y < H - 100:
        d.rectangle([25, y, 25 + 200 + (k * 97) % (W - 260), y + 22], fill=(30, 30, 30))
        y, k = y + 40, k + 1
    return page


def datapage(seed: int, thumb=None, frac=0.18, W=720, H=1560):
    from PIL import Image
    page, d = phone(seed, W, H)
    r = random.Random(seed)
    if thumb is not None:
        tw = int(W * frac)
        fr = _frame(thumb)
        page.paste(fr.resize((tw, int(tw * fr.size[1] / fr.size[0])), Image.LANCZOS), (25, 200))
    for i in range(10):
        y = 480 + i * 80
        d.rectangle([25, y, 200, y + 34], fill=(30, 30, 30))
        d.rectangle([W - 200, y, W - 25, y + 34], fill=(r.randint(0, 255), 80, 80))
    d.line([(25 + i * 40, 1350 - r.randint(0, 140)) for i in range(17)], fill=(255, 60, 60), width=4)
    return page


def half_visible(att, seed: int, W=720, H=1560):
    page, _d = phone(seed, W, H)
    fr = att.resize((W, int(W * att.size[1] / att.size[0])))
    page.paste(fr, (0, H - int(fr.size[1] * 0.45)))
    return page


def copy_of(att, crop=0.03, width=640):
    from PIL import Image
    w, h = att.size
    c = att.crop((int(w * crop), int(h * crop), int(w * (1 - crop)), int(h * (1 - crop))))
    return c.resize((width, int(width * c.size[1] / c.size[0])), Image.LANCZOS)


def enc(im, fmt="JPEG", q=85, exif=None) -> bytes:
    buf = io.BytesIO()
    if fmt == "HEIF":
        import pillow_heif
        pillow_heif.register_heif_opener()
        im.save(buf, format="HEIF", quality=90)
    elif fmt == "PNG":
        im.save(buf, format="PNG")
    elif exif is not None:
        im.save(buf, format="JPEG", quality=q, exif=exif)
    else:
        im.save(buf, format="JPEG", quality=q)
    return buf.getvalue()


def rotated_jpeg(im) -> bytes:
    """像素转 90° 存、EXIF 方向写 6: 解图要按 EXIF 摆回来才对得上。"""
    from PIL import Image
    ex = Image.Exif()
    ex[0x0112] = 6
    return enc(im.transpose(Image.ROTATE_90), exif=ex.tobytes())


# ── §1 ───────────────────────────────────────────────────────────────────────────────────────────
@functools.lru_cache(maxsize=None)
def matcher_cases() -> tuple:
    """每种情形: (说明, 截图字节, [附件 (字节, 解法)], orb_ok, 要的结果, 要的档 (None = 不管))。"""
    from PIL import Image
    s = [scene(11, v) for v in range(3)]
    other = scene(77, 0)
    near = s[0].point(lambda x: min(255, x + 3))
    phone_img = scene(23, 0, size=(500, 1050))      # 高 ÷ 宽 = 2.1, 手机屏比例
    j = lambda im: (enc(im), "auto")                # noqa: E731
    cases = [
        ("详情页显示的是第 1 个附件", enc(detail(s[0], 1)), [j(x) for x in s], False, "first", "big"),
        ("划到了第 2 个附件", enc(detail(s[1], 2)), [j(x) for x in s], False, "other", "big"),
        ("别的帖的图 (认错了就是假对上)", enc(detail(other, 3)), [j(x) for x in s], True, "no_page", None),
        ("两个附件是同一张图 (拉不开)", enc(detail(s[0], 4)), [j(s[0]), (enc(near, q=70), "auto"), j(s[2])], False, "ambiguous", "big"),
        ("左右翻转了的页面", enc(detail(s[0], 5, flip=True)), [j(x) for x in s], False, "no_page", None),
        ("截图就是那个附件本身 (四边裁一点、重新压缩)", enc(copy_of(s[0])), [j(x) for x in s], False, "self_copy", "big"),
        ("截图就是手机屏比例的那张图", enc(copy_of(phone_img, crop=0.0, width=500)), [j(phone_img), j(s[1])], False,
         "self_copy_phone", "big"),
        ("数据页角上的封面小图", enc(datapage(6, s[0], 0.2)), [j(x) for x in s], False, "first", "thumb"),
        ("没有封面的数据页", enc(datapage(8)), [j(x) for x in s[:2]], True, "no_page", None),
        ("截图存成转了 90° + EXIF 方向", rotated_jpeg(detail(s[0], 9)), [j(x) for x in s], False, "first", "big"),
        ("附件是 HEIC", enc(detail(s[0], 10)), [(enc(x, "HEIF"), "heic") for x in s], False, "first", "big"),
        ("截图是带透明的 PNG", enc(detail(s[1], 12).convert("RGBA"), "PNG"), [j(x) for x in s], False, "other", "big"),
        ("封面只露出一半 (ORB 兜底)", enc(half_visible(s[0], 13)), [j(x) for x in s[:2]], True, "first", "orb"),
        ("封面只露出一半, 兜底关了", enc(half_visible(s[0], 13)), [j(x) for x in s[:2]], False, "no_page", None),
    ]
    flat = enc(scene(5, flat=True))
    return tuple(cases), flat, enc(Image.new("RGB", (8, 8)))[:40]


@functools.lru_cache(maxsize=None)
def matcher_outcomes() -> tuple:
    import cover_match as M
    cases, flat, broken = matcher_cases()

    def one(case):
        what, shot_b, atts_b, orb_ok, _want, _via = case
        shot = M.Shot(M.decode_gray(shot_b, M.SHOT_LONG))
        atts = [M.Att(M.decode_gray(b, M.ATT_LONG, dec)) for b, dec in atts_b]
        rec = {"aspect": shot.aspect, "atts": [M.pair_record(shot, a) for a in atts]}
        res, via = M.classify_shot(rec, {"big": M.FLOOR, "thumb": M.FLOOR}, orb_ok)
        best = max((r["big"][0] for r in rec["atts"] if r), default=-1)
        return what, res, via, round(best, 3)
    with ThreadPoolExecutor(max_workers=4) as ex:
        out = tuple(ex.map(one, cases))
    fa = M.Att(M.decode_gray(flat, M.ATT_LONG))
    try:
        M.decode_gray(broken, M.ATT_LONG)
        bad = "decoded"
    except M.CoverError as e:
        bad = e.status
    return out, (fa.low, fa.texture), bad


def sec1(M, c) -> str:
    out, (flat_low, flat_tex), bad = matcher_outcomes()
    cases = matcher_cases()[0]
    for (what, res, via, best), case in zip(out, cases):
        want, want_via = case[4], case[5]
        assert res == want and (want_via is None or via == want_via), \
            f"{what}: 要 {want}" + (f" (经 {want_via})" if want_via else "") + f", 实际 {res} (经 {via}), 大图一档最高 {best}"
        if what == "左右翻转了的页面":
            assert best < M.FLOOR, f"翻转之后大图一档还有 {best}, 过了 0.80"
    assert flat_low and flat_tex < M.LOW_TEXTURE_STD, f"平涂渐变的图要记 low_texture: 纹理 {flat_tex:.2f}"
    assert bad == "decode_failed", f"解不开的字节只抛状态词 decode_failed: {bad}"
    return f"合成图 {len(out)} 种都判对 (认对 / 认错 / 拉不开 / 翻转 / self_copy / 小图 / EXIF / HEIC / ORB); 平涂的图 low_texture"


# ════════════════════════════════════════════════════════════════════
# §2 判一张截图、一篇帖
# ════════════════════════════════════════════════════════════════════
def R(big, thumb=0.30, orb=None, aspect=1.333, implied=0.9):
    return {"aspect": aspect, "big": (big, implied), "thumb": (thumb, 0.15), "orb": orb}


def sec2(M, c) -> str:
    thr = {"big": 0.80, "thumb": 0.85}
    sh = lambda *atts, aspect=2.17: {"aspect": aspect, "atts": list(atts)}   # noqa: E731
    cases = [
        ("第 1 个过门槛、拉开了", sh(R(0.93), R(0.40)), False, ("first", "big")),
        ("第 2 个过门槛、拉开了", sh(R(0.40), R(0.93)), False, ("other", "big")),
        ("刚好在门槛上", sh(R(0.80), R(0.69)), False, ("first", "big")),
        ("差一点没过门槛", sh(R(0.7999), R(0.30)), False, ("no_page", None)),
        ("前两名差 0.09 (拉不开)", sh(R(0.93), R(0.84)), False, ("ambiguous", "big")),
        ("前两名差 0.10 (刚好拉开)", sh(R(0.93), R(0.83)), False, ("first", "big")),
        ("第二名没过门槛也算拉不开", sh(R(0.86), R(0.79)), False, ("ambiguous", "big")),
        ("大图没过、小图过了", sh(R(0.50, thumb=0.90), R(0.40, thumb=0.30)), False, ("first", "thumb")),
        ("大图拉不开, 小图清楚: 大图先判", sh(R(0.90, thumb=0.95), R(0.85, thumb=0.30)), False, ("ambiguous", "big")),
        ("小图的门槛另算 (0.84 没过 0.85)", sh(R(0.50, thumb=0.84), R(0.40)), False, ("no_page", None)),
        ("主做法没认出, ORB 认出第 2 个", sh(R(0.5, orb=(0.30, "big", 0.9)), R(0.5, orb=(0.92, "big", 0.9))), True, ("other", "orb")),
        ("ORB 认出来了但兜底不能用", sh(R(0.5, orb=(0.92, "big", 0.9)), R(0.5)), False, ("no_page", None)),
        ("ORB 落在小图那一档, 按小图的门槛", sh(R(0.5, orb=(0.84, "thumb", 0.2)), R(0.5)), True, ("no_page", None)),
        ("截图就是第 1 个附件本身", sh(R(0.97, aspect=1.5, implied=1.0), R(0.3), aspect=1.52), False, ("self_copy", "big")),
        ("截图就是手机屏比例的那张图", sh(R(0.97, aspect=2.0, implied=1.0), aspect=2.05), False, ("self_copy_phone", "big")),
        ("显示宽 ≥ 0.95, 但截图是手机屏 (宽高比差得远)", sh(R(0.97, aspect=1.333, implied=1.0)), False, ("first", "big")),
        ("宽高比对上了, 显示宽只有 0.94", sh(R(0.97, aspect=1.5, implied=0.94), aspect=1.5), False, ("first", "big")),
        ("宽高比差 5% 以内", sh(R(0.97, aspect=2.0, implied=1.0), aspect=2.099), False, ("self_copy_phone", "big")),
        ("self_copy 也要先拉开", sh(R(0.97, aspect=1.5, implied=1.0), R(0.90), aspect=1.5), False, ("ambiguous", "big")),
        ("附件纹理太少 (None) 不比", sh(None, R(0.93)), False, ("other", "big")),
    ]
    for what, s, orb_ok, want in cases:
        got = M.classify_shot(s, thr, orb_ok)
        assert got == want, f"{what}: 要 {want}, 实际 {got}"
    agg = [(["first", "no_page"], "first"), (["other"], "other"), (["first", "other"], "ambiguous"),
           (["ambiguous", "no_page"], "ambiguous"), (["first", "ambiguous"], "first"), (["self_copy", "no_page"], "self_copy"),
           (["self_copy", "first"], "first"), (["self_copy_phone"], "self_copy"), (["no_page", "no_page"], "no_page"), ([], "no_page")]
    for rs, want in agg:
        assert M.aggregate_post(rs) == want, f"一篇帖 {rs}: 要 {want}, 实际 {M.aggregate_post(rs)}"
    i37 = [(["no_page", "other"], "exposed"), (["ambiguous"], "exposed"), (["self_copy", "self_copy_phone"], "self_copy"),
           (["self_copy_phone"], "self_copy_phone"), (["no_page"], "no_page")]
    for rs, want in i37:
        assert M.aggregate_i37(rs) == want, f"I-37 {rs}: 要 {want}, 实际 {M.aggregate_i37(rs)}"
    m = M.shot_margin(sh(R(0.70, thumb=0.95)), thr)
    assert m is not None and abs(m - 0.10) < 1e-9, f"离门槛多远取两档里最好的那一档: {m}"
    assert M.shot_margin(sh(R(0.97, aspect=1.5, implied=1.0), aspect=1.5), thr) is None, "self_copy 那样的截图不进「拉开」那条"
    return f"{len(cases)} 张截图、{len(agg)} 种合法、{len(i37)} 种 I-37 都对; 先大图、再小图、再 ORB; self_copy 要过门槛、拉开、宽高比对上"


# ════════════════════════════════════════════════════════════════════
# §3 门槛和校准的关
# ════════════════════════════════════════════════════════════════════
def sec3(M, c) -> str:
    T = M.threshold_from_negatives
    base = [0.30] * 298
    cases = [
        ("300 对, 第二高 0.80", base + [0.80, 0.93], (0.85, None)),
        ("300 对, 一对真露出来的 0.99 不顶门槛", base + [0.70, 0.99], (0.80, None)),
        ("300 对, 第二高 0.91 → 0.96 高过 0.95", base + [0.91, 0.92], (None, "threshold_too_high")),
        ("300 对, 第二高 0.90 → 0.95 刚好", base + [0.90, 0.99], (0.95, None)),
        ("299 对用最高分", base[:297] + [0.70, 0.79], (0.84, None)),
        ("299 对, 最高 0.92 → 0.97", base[:297] + [0.50, 0.92], (None, "threshold_too_high")),
        ("都很低 → 下限 0.80", base + [0.40, 0.45], (0.80, None)),
        ("第二高 0.761 → 0.811", base + [0.761, 0.99], (0.811, None)),
        ("一对都没有", [], (None, "no_negatives")),
    ]
    for what, scores, want in cases:
        got = T(scores)
        assert got == want, f"{what}: 要 {want}, 实际 {got}"
    assert M.MIN_NEG_PAIRS == 300 and M.FLOOR == 0.80 and M.CAP == 0.95 and M.NEG_MARGIN == 0.05
    for n_pairs, n_over, want in ((100, 1, False), (100, 2, True), (40, 1, True), (50, 1, False), (0, 0, False), (300, 2, True)):
        assert M.project_neg_bad(n_pairs, n_over) is want, f"项目自己那一组 {n_over}/{n_pairs}: 要 {want}"
    for margins, want in (([0.2] * 9 + [0.0], False), ([0.2] * 8 + [0.0, -0.05], True), ([0.2] * 9 + [0.049], False),
                          ([0.2] * 8 + [0.049, 0.01], True), ([0.2] * 9 + [0.05], False), ([0.2] * 8 + [0.05, -0.2], False),
                          ([0.2] * 8 + [-0.1, -0.1], True), ([], False), ([-0.5] * 5, False)):
        assert M.band_bad(margins)[0] is want, f"挨着门槛的 {margins[-3:]}: 要 {want}"
    for hits, n, want in ((0, 35, True), (0, 34, False), (1, 40, False), (1, 60, True), (0, 0, False), (0, 100, True)):
        assert M.no_hit_calib(hits, n) is want, f"单图帖 {hits}/{n}: 校准就砍要 {want}"
    thr = {"big": 0.85, "thumb": 0.90}
    assert M.orb_usable([{"orb": (0.84, "big", 1)}, {"orb": (0.89, "thumb", 1)}, {"orb": None}], thr)
    assert not M.orb_usable([{"orb": (0.85, "big", 1)}], thr), "兜底在反例上过了门槛, 判定就不用兜底"
    assert not M.orb_usable([{"orb": (0.95, "thumb", 1)}], thr)
    assert M.orb_usable([{"orb": (0.99, "thumb", 1)}], {"big": 0.85, "thumb": None}), "那一档判不了, 兜底在那一档上不算"
    assert M.neg_over({"big": 0.5, "thumb": 0.90}, thr) and not M.neg_over({"big": 0.849, "thumb": 0.899}, thr)
    return f"门槛 {len(cases)} 种 (第二高 / 最高 / 下限 / 封顶 / 没有反例); 项目自己那一组; 挨着门槛; 35 篇才砍; 兜底能不能用"


# ════════════════════════════════════════════════════════════════════
# §4 判定的关
# ════════════════════════════════════════════════════════════════════
def sec4(M, c) -> str:
    V = M.i36_verdict
    for first, decided, want in ((20, 20, "confirmed"), (24, 25, "confirmed"), (29, 30, "confirmed"), (55, 60, "confirmed"),
                                 (19, 20, "cannot_judge"), (27, 30, "cannot_judge"), (45, 50, "cannot_judge"),
                                 (19, 19, "cannot_judge"), (0, 25, "not_cover"), (5, 25, "not_cover"), (8, 25, "cannot_judge")):
        got = V(first, decided - first, None)
        assert got[0] == want, f"I-36 {first}/{decided}: 要 {want}, 实际 {got}"
    assert V(19, 0, None)[1] == "too_few_decided" and V(27, 3, None)[1] == "in_between"
    assert V(30, 0, "cover_not_in_attachments")[:2] == ("cannot_judge", "cover_not_in_attachments"), "两道关没过就判不了"
    # a: 多图帖对上比例
    ok, up, lo = M.gate_a(10, 40, 50, 60)
    assert not ok and up < 0.7 * lo, f"多图帖 10/40 对上、单图帖 50/60: 判不了 ({up:.3f} < 0.7 × {lo:.3f})"
    assert M.gate_a(20, 40, 50, 60)[0], "多图帖 20/40、单图帖 50/60: 过"
    assert M.gate_a(5, 30, 0, 12)[0], "单图帖一篇没中: 0.7 × 0 拦不住任何项目"
    # b: 同篇第二名
    t, info = M.sibling_gate([0.5] * 98 + [0.81, 0.82], 0.80)
    assert t == 0.80 and not info["raised"], f"100 个里 2 个过门槛 (2%) 不提: {t} {info}"
    t, info = M.sibling_gate([0.5] * 97 + [0.81, 0.82, 0.83], 0.80)
    assert t == 0.87 and info["raised"], f"3% 过门槛 → 提到 99 分位 0.82 + 0.05: {t} {info}"
    t, info = M.sibling_gate([0.5] * 90 + [0.92] * 10, 0.85)
    assert t is None, f"提完 0.97 高过 0.95 → 判不了: {t} {info}"
    t, _ = M.sibling_gate([0.5] * 95 + [0.81] * 5, 0.90)
    assert t == 0.90, "过 0.80 但没过这一档的门槛的不算"
    assert M.sibling_gate([], 0.8)[0] == 0.8
    assert M.percentile([0.1, 0.2, 0.3], 0.99) == 0.3 and M.percentile(list(range(1, 201)), 0.99) == 198
    # 判定那一趟自己配的反例
    for n, over, want in ((300, 2, False), (300, 4, True), (100, 1, False), (50, 1, False), (100, 2, True), (150, 2, True),
                          (250, 2, False)):
        assert M.neg_drift_bad(n, over) is want, f"neg_drift {over}/{n}: 要 {want}"
    # I-37
    for exposed, self_copy, n, want in ((22, 0, 30, ("own_image", None)), (20, 0, 30, ("cannot_judge", "in_between")),
                                        (1, 3, 30, ("not_own", None)), (2, 6, 30, ("cannot_judge", "self_copy_mostly")),
                                        (0, 5, 30, ("not_own", None)), (29, 0, 29, ("cannot_judge", "too_few")),
                                        (3, 0, 40, ("not_own", None)), (60, 30, 100, ("own_image", None))):
        got = M.i37_verdict(exposed, self_copy, n)[:2]
        assert got == want, f"I-37 露出来 {exposed}、self_copy {self_copy}、比过 {n}: 要 {want}, 实际 {got}"
    # 三种停法
    S = M.should_stop
    assert S(80, 70, 60, 60, 150) == "decided_60" and S(80, 70, 59, 59, 150) is None
    assert S(30, 30, 0, 0, 150) == "no_hit_30" and S(30, 29, 0, 0, 150) is None and S(30, 30, 0, 1, 150) is None
    assert S(150, 140, 10, 20, 150) == "cap" and S(149, 140, 10, 20, 150) is None and S(40, 40, 3, 5, 40) == "cap"
    return "I-36 的边界 (20/20、24/25、29/30、55/60 过; 19/20、27/30、45/50 不过); a、b 两道关; neg_drift; I-37 的边界; 三种停法"


# ════════════════════════════════════════════════════════════════════
# §5 「校准结果」一行
# ════════════════════════════════════════════════════════════════════
def _good_line(M) -> str:
    thr = {("D", "big"): 0.84, ("D", "thumb"): "threshold_too_high", ("R", "big"): 0.872, ("R", "thumb"): 0.9}
    return M.build_calib_line(thr, {"D": True, "R": False}, {("TUGE_phase1", "R"): "no_hit_calib"},
                              {("D", "XIWU_phase2"): (30, 42), ("R", "TUGE_phase1"): (0, 12), ("R", "SPX_phase1"): (40, 60)})


def _resign(M, body: str) -> str:
    return f"{body};sha={M._digest(body)}"


def sec5(M, c) -> str:
    line = _good_line(M)
    assert re.fullmatch(r"cm1;[A-Za-z0-9_.,:;/=]+;sha=[0-9a-f]{8}", line), f"这一行只有那几种字符: {line}"
    body = line[:line.rindex(";sha=")]
    assert line.endswith(hashlib.sha256(body.encode()).hexdigest()[:8]), "行尾是前面内容 sha256 的前 8 位"
    got, why, _d = M.parse_calib_line(line)
    assert why is None and got["thr"][("D", "big")] == 0.84 and got["thr"][("D", "thumb")] == "threshold_too_high"
    assert got["orb"] == {"D": True, "R": False} and got["cut"] == {("TUGE_phase1", "R"): "no_hit_calib"}
    assert got["hits"][("R", "SPX_phase1")] == (40, 60) and got["all"] == {"D": (30, 42), "R": (40, 72)}
    assert M.parse_calib_line("  " + line + "\n")[1] is None, "前后的空白不算抄错"
    assert M.class_thresholds(got, "D") == {"big": 0.84, "thumb": None} and M.class_reason(got, "D") is None
    bad_cases = [
        ("改了一个门槛 (校验码没跟着改)", line.replace("R.big:0.872", "R.big:0.827"), "checksum"),
        ("校验码抄错一位", line[:-1] + ("0" if line[-1] != "0" else "1"), "checksum"),
        ("少抄了最后一截", line[:-3], "format"),
        ("门槛 0.790 (校验码重算过)", _resign(M, body.replace("D.big:0.840", "D.big:0.790")), "threshold_range"),
        ("门槛 0.960 (校验码重算过)", _resign(M, body.replace("D.big:0.840", "D.big:0.960")), "threshold_range"),
        ("合计和逐项对不上 (校验码重算过)", _resign(M, body.replace("R:40/72", "R:41/72")), "inconsistent"),
        ("中的比比的多 (校验码重算过)", _resign(M, body.replace("TUGE_phase1:0/12", "TUGE_phase1:13/12")), "format"),
        ("少一档门槛 (校验码重算过)", _resign(M, body.replace(",R.thumb:0.900", "")), "format"),
        ("认不得的原因词 (校验码重算过)", _resign(M, body.replace("threshold_too_high", "too_high")), "format"),
        ("塞了命令和换行", "cm1;$(touch PWNED)\n::error::x;sha=00000000", "format"),
        ("中文抄进来了", "校准结果 " + line, "format"),
        ("版本不对", "cm2" + line[3:], "format"),
        ("太长", line + "," * 5000, "format"),
    ]
    for what, raw, detail in bad_cases:
        got, why, d = M.parse_calib_line(raw)
        assert got is None and why == "calib_bad" and d == detail, f"{what}: 要 calib_bad ({detail}), 实际 {why} ({d})"
    for raw in (None, "", "   \n"):
        assert M.parse_calib_line(raw)[1] == "calib_missing", f"{raw!r}: 要 calib_missing"
    return f"出了能读回、行尾校验码; 抄错 {len(bad_cases)} 种都是 calib_bad (不回显原文); 空的是 calib_missing"


# ════════════════════════════════════════════════════════════════════
# §6 整趟 (假库、假飞书、假分数)
# ════════════════════════════════════════════════════════════════════
class World:
    """假的库: 有首图的帖、它们的附件和截图 (全是带 CANARY 的假值); 假分数表: (截图 token, 附件 token) → 分数。"""

    def __init__(self, M):
        self.M = M
        self.notes, self.sources, self.scores, self.aspect = [], [], {}, {}
        self.n = 0
        self.dhash = {}

    def tok(self, kind: str) -> str:
        self.n += 1
        return f"{CANARY}{kind}{self.n:05d}tok"

    def post(self, pid: str, n_atts: int, shots: int = 1, *, col="笔记配图", shotcol="相关截图", platform="xiaohongshu",
             account=None, extra_shots: dict | None = None) -> dict:
        nid = f"{CANARY}-note-{self.n:05d}-{pid}"
        atts = [self.tok("A") for _ in range(n_atts)]
        sh = [self.tok("S") for _ in range(shots)]
        f = lambda t, nm: {"file_token": t, "name": f"{CANARY}_{nm}_{t}.jpg", "type": "image/jpeg", "size": 1234,   # noqa: E731
                           "url": f"https://open.feishu.cn/open-apis/drive/v1/medias/{t}/download?extra={CANARY}EXTRA"}
        cols = {col: [f(t, "img") for t in atts], shotcol: [f(t, "shot") for t in sh]}
        for k, v in (extra_shots or {}).items():
            cols[k] = [f(t, "rel") for t in v]
        self.notes.append({"note_id": nid, "project_id": pid, "account_id": account or f"{CANARY}acct{self.n}",
                           "platform": platform, "publish_url": f"https://www.xiaohongshu.com/explore/{CANARY}{self.n}",
                           "content_sha": f"{CANARY}sha{self.n}", "cols": cols})
        self.sources.append({"note_id": nid, "project_id": pid, "source_column": col, "n_files": n_atts})
        return {"nid": nid, "atts": atts, "shots": sh, "rank": self.M._rank(nid)}

    def set(self, shot: str, att: str, big=None, thumb=None, orb=None, implied=None):
        cur = self.scores.get((shot, att), {})
        if big is not None:
            cur["big"] = big
        if thumb is not None:
            cur["thumb"] = thumb
        if orb is not None:
            cur["orb"] = orb
        if implied is not None:
            cur["implied"] = implied
        self.scores[(shot, att)] = cur


def build_world(M) -> tuple[World, dict]:
    w = World(M)
    roles: dict = {}
    # 单图帖 (校准)
    for i in range(10):
        p = w.post("SYNA_phase1", 1, 2)
        w.set(p["shots"][0], p["atts"][0], big=0.95)
    for i in range(36):
        w.post("SYNB_phase1", 1, 2)                         # 一篇都没中 → 校准就砍 (35 篇起)
    for i in range(34):
        w.post("SYNE_phase1", 1, 1)                         # 34 篇没中 → 不砍, 第二天先比 30 篇
    for i in range(30):
        p = w.post("SYNH_phase1", 1, 1)
        w.set(p["shots"][0], p["atts"][0], big=0.95)
    for i in range(6):
        p = w.post("SYND_phase1", 1, 1, shotcol="发布截图")
        w.set(p["shots"][0], p["atts"][0], big=0.93)
    syns = [w.post("SYNS_phase1", 1, 1, account=f"{CANARY}sameacct") for _ in range(3)]   # 同一个账号: 主页截图里互相露出来
    for a in syns:
        w.set(a["shots"][0], a["atts"][0], big=0.95)
        for b in syns:
            if b is not a:
                w.set(a["shots"][0], b["atts"][0], big=0.97)
    rio = []
    for i in range(35):                                      # RIO: 只给反例 (单图帖不进「应该对上」), 判定那一趟做 I-37
        p = w.post("RIO_phase1", 1, 1, col="内容配图", shotcol="笔记截图")
        rio.append(p)
    for i in range(10):
        w.post("TXQ_phase1", 1, 1, col="内容配图", shotcol="笔记截图")
    lnkt = [w.post("LNKT_phase1", n, 1, col="内容配图", shotcol="发布截图（含评论）", platform="douyin") for n in (1, 1, 2, 3)]
    # 多图帖 (判定), 按抽的次序 (md5 排) 定每篇是什么
    def multi(pid, k, shotcol="相关截图"):
        ps = [w.post(pid, 2, 1, shotcol=shotcol) for _ in range(k)]
        return sorted(ps, key=lambda p: p["rank"])
    for p in multi("SYNA_phase1", 80):                       # 都是第 1 个 → 判出来满 60 就停 → 确认
        w.set(p["shots"][0], p["atts"][0], big=0.95)
    syb = multi("SYNB_phase1", 5)                           # 校准砍了: 不下载
    syne = multi("SYNE_phase1", 40)                         # 一篇都对不上 → 头 30 篇停
    for p in multi("SYNC_phase1", 160):                      # 都拉不开 → 抽满 150 停 (最高分没高过门槛 0.10, 不进同篇第二名那道关)
        w.set(p["shots"][0], p["atts"][0], big=0.86)
        w.set(p["shots"][0], p["atts"][1], big=0.85)
    for i, p in enumerate(multi("SYND_phase1", 25, "发布截图")):   # 24 / 25 → 下界 0.805 → 确认
        w.set(p["shots"][0], p["atts"][0 if i else 1], big=0.93)
    for i, p in enumerate(multi("SYNF_phase1", 30, "发布截图")):   # 27 / 30 → 下界 0.744 → 判不了 (中间)
        w.set(p["shots"][0], p["atts"][0 if i >= 3 else 1], big=0.93)
    for p in multi("SYNG_phase1", 25):                       # 都是第 2 个 → 上界 0.133 → 先传的不是封面
        w.set(p["shots"][0], p["atts"][1], big=0.95)
    for i, p in enumerate(multi("SYNH_phase1", 122)):        # 22 / 122 对上, 单图帖 30 / 30 → a 没过
        if i % 5 == 0 and i < 110:
            w.set(p["shots"][0], p["atts"][0], big=0.95)
    for p in multi("SYNI_phase1", 10, "发布截图"):            # 同篇第二名 0.85 过了门槛 → D 类大图的门槛提到 0.90
        w.set(p["shots"][0], p["atts"][0], big=0.99)
        w.set(p["shots"][0], p["atts"][1], big=0.85)
    # I-37: 30 篇发布页里露出来, 5 篇笔记截图就是图本身
    for i, p in enumerate(sorted(rio, key=lambda p: p["rank"])):
        if i < 30:
            w.set(p["shots"][0], p["atts"][0], big=0.93)
        else:
            w.set(p["shots"][0], p["atts"][0], big=0.97, implied=1.0)
            w.aspect[p["shots"][0]] = 1.333
    roles.update({"lnkt": lnkt, "synb_multi": syb, "syne_multi": syne})
    return w, roles


class FakeStore:
    def __init__(self, w: World, boom: Exception | None = None):
        self.w, self.boom, self.calls = w, boom, []

    def sources(self):
        self.calls.append("sources")
        if self.boom:
            raise self.boom
        return [dict(r) for r in self.w.sources]

    def notes(self, projects):
        self.calls.append("notes")
        return [dict(n) for n in self.w.notes if n["project_id"] in projects]


class RefusedError(Exception):
    def __init__(self):
        super().__init__(f"401 Bearer {KEY_CANARY} {CANARY}")
        self.status = "auth_failed"


def fake_run(M, w: World, argv: list, *, store=None, check="ok", refuse=False) -> tuple[int, str, dict, list, FakeStore]:
    """check: "ok" / "failed" 换成假的自检; None 用真的自检 (真的会去下载)。"""
    calls: list = []
    st = store or FakeStore(w)

    def download(f):
        calls.append(f["file_token"])
        if refuse:
            raise RefusedError()
        return b"x" + f["file_token"].encode()

    def prep_att(b, f):
        t = f["file_token"]
        return SimpleNamespace(token=t, low=False, aspect=1.333, dhash=int(hashlib.sha256(t.encode()).hexdigest(), 16))

    def prep_shot(b, f):
        t = f["file_token"]
        return SimpleNamespace(token=t, aspect=w.aspect.get(t, 2.17))

    def pair(shot, att):
        if att is None or att.low:
            return None
        s = w.scores.get((shot.token, att.token), {})
        return {"aspect": att.aspect, "big": (s.get("big", 0.30), s.get("implied", 0.9)), "thumb": (s.get("thumb", 0.30), 0.15),
                "orb": s.get("orb")}

    def fake_check(run, cands):
        return {"status": check, "candidates": len(cands)}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = M.main(argv + ["--workers", "3"], store=st, download=download, pair=pair, prepare_shot=prep_shot,
                    prepare_att=prep_att, check=fake_check if check else None, env={})
    text = buf.getvalue()
    return rc, text, (json.loads(text) if text.strip() else {}), calls, st


def _no_leak(what: str, text: str) -> None:
    assert text.isascii(), f"{what}: 输出不是全 ASCII"
    for bad in (CANARY, KEY_CANARY, URL_CANARY, "xiaohongshu.com", "feishu.cn", "explore/", ".jpg", "PWNED"):
        assert bad not in text, f"{what}: 输出里出现了 {bad!r}"


def sec6(M, c) -> str:
    w, roles = build_world(M)
    lnkt_tokens = {t for p in roles["lnkt"] for t in p["atts"] + p["shots"]}
    # ── 校准 ──
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate"])
    _no_leak("校准", text)
    assert rc == 0 and rep["status"] == "ok" and rep["tool"] == "cover-match" and rep["step"] == "calibrate", f"校准: {rc} {rep.get('status')}"
    assert not lnkt_tokens & set(calls), "LNKT (抖音) 的文件被下载了"
    assert rep["skipped_douyin"] == {"LNKT_phase1": 4}, f"LNKT 跳过 4 篇: {rep['skipped_douyin']}"
    r = rep["classes"]["R"]
    assert r["thresholds"] == {"big": 0.8, "thumb": 0.8}, f"R 类的门槛: {r['thresholds']} (同账号的 0.97 不能顶门槛)"
    assert r["same_account"] == {"pairs": 2, "over": 2}, f"同账号的对子单独数: {r['same_account']}"
    assert r["negatives"]["big"]["max"] == 0.3, f"同账号的对子不进反例那一组: {r['negatives']['big']}"
    line = rep["calib_line"]
    got, why, _d = M.parse_calib_line(line)
    assert why is None, f"校准出的那一行自己读不回: {why}"
    assert got["cut"] == {("SYNB_phase1", "R"): "no_hit_calib"}, f"36 篇没中的砍、34 篇的不砍: {got['cut']}"
    assert got["hits"] == {("R", "SYNA_phase1"): (10, 10), ("R", "SYNB_phase1"): (0, 36), ("R", "SYNE_phase1"): (0, 34),
                           ("R", "SYNH_phase1"): (30, 30), ("R", "SYNS_phase1"): (3, 3), ("D", "SYND_phase1"): (6, 6)}, \
        f"单图帖命中数 (RIO / TXQ 不进): {got['hits']}"
    assert rep["projects"]["RIO_phase1"]["D"]["neg_pairs"] > 0 and rep["projects"]["RIO_phase1"]["D"]["compared"] == 0
    # ── 判定: 没有这一行 / 抄错了 → 什么都不读、不下载、退出码 0 ──
    for what, extra, word in (("没给 calib", [], "calib_missing"), ("calib 是空的", ["--calib="], "calib_missing"),
                              ("改了一个数", ["--calib=" + line.replace("R.big:0.800", "R.big:0.810")], "calib_bad"),
                              ("塞了命令", ["--calib=$(touch PWNED)\n::error::x"], "calib_bad")):
        rc2, text2, rep2, calls2, st2 = fake_run(M, w, ["--step", "verdict"] + extra)
        _no_leak(what, text2)
        assert rc2 == 0 and rep2["status"] == word and not calls2 and not st2.calls, \
            f"{what}: 要 {word}、退出码 0、一个文件都不下载、不读库: {rc2} {rep2.get('status')} 下载 {len(calls2)} 读库 {st2.calls}"
        assert "i36" not in rep2 and "selfcheck" not in rep2, f"{what}: 什么都不判"
    # ── 判定 ──
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "verdict", "--calib=" + line])
    _no_leak("判定", text)
    assert rc == 0 and rep["status"] == "ok", f"判定: {rc} {rep.get('status')}"
    assert text.index('"calib"') < text.index('"i36"'), "Summary 先回显抄进来的门槛, 再出结论"
    assert rep["calib"]["line"] == line and rep["calib"]["cut"] == {"SYNB_phase1.R": "no_hit_calib"}
    assert not lnkt_tokens & set(calls), "判定那一趟下载了 LNKT 的文件"
    assert not {t for p in roles["synb_multi"] for t in p["atts"] + p["shots"]} & set(calls), "校准砍掉的项目第二天不该下载"
    i36 = rep["i36"]
    want = {"SYNA_phase1": ("confirmed", None, "decided_60"), "SYNB_phase1": ("cannot_judge", "no_hit_calib", None),
            "SYNC_phase1": ("cannot_judge", "too_few_decided", "cap"), "SYND_phase1": ("confirmed", None, "exhausted"),
            "SYNE_phase1": ("cannot_judge", "no_hit_30", "no_hit_30"), "SYNF_phase1": ("cannot_judge", "in_between", "exhausted"),
            "SYNG_phase1": ("not_cover", None, "exhausted"), "SYNH_phase1": ("cannot_judge", "cover_not_in_attachments", "exhausted"),
            "SYNI_phase1": ("cannot_judge", "too_few_decided", "exhausted")}
    assert set(i36) == set(want), f"判了哪些项目: {sorted(i36)}"
    for pid, (v, why, stopped) in want.items():
        e = i36[pid]
        assert (e["verdict"], e["reason"], e.get("stopped")) == (v, why, stopped), \
            f"{pid}: 要 {(v, why, stopped)}, 实际 {(e['verdict'], e['reason'], e.get('stopped'))}"
    assert i36["SYNA_phase1"]["decided"] == 60 and i36["SYNC_phase1"]["classes"]["R"]["compared"] == 150
    assert i36["SYNE_phase1"]["classes"]["R"]["compared"] == 30
    assert sum(1 for p in roles["syne_multi"] if p["atts"][0] in set(calls)) == 30, "SYNE 只下载了头 30 篇多图帖"
    assert i36["SYND_phase1"]["first_lower"] == 0.805 and i36["SYNH_phase1"]["gate_a"]["R"]["single_from"] == "project"
    assert i36["SYNA_phase1"]["gate_a"]["R"]["single_from"] == "pooled", "单图帖不到 20 篇用同一类合起来的"
    th = rep["thresholds"]["D"]["big"]
    assert th["copied"] == 0.8 and th["final"] == 0.9 and th["sibling"]["raised"], f"同篇第二名过门槛的超过 2%, 门槛提到 0.90: {th}"
    assert rep["thresholds"]["R"]["big"]["final"] == 0.8
    assert rep["neg_drift"]["R"]["bad"] is False and rep["neg_drift"]["R"]["pairs"] > 0
    i37 = rep["i37"]
    assert i37["RIO_phase1"]["verdict"] == "own_image" and i37["RIO_phase1"]["counts"] == {"exposed": 30, "self_copy": 5}, \
        f"RIO: {i37['RIO_phase1']}"
    assert (i37["TXQ_phase1"]["verdict"], i37["TXQ_phase1"]["reason"]) == ("cannot_judge", "too_few")
    cut_rio = dict(got, cut={**got["cut"], ("RIO_phase1", "D"): "project_neg_over"})
    ex = {"aspect": 2.17, "atts": [R(0.93)]}
    v37 = M.finish_verdict(cut_rio, {}, {}, {}, {"RIO_phase1": [1]}, {"RIO_phase1": {"posts": [{"D": [ex], "R": []}] * 40,
                                                                                      "status": {}, "ended": "done"}}, {})
    assert (v37["i37"]["RIO_phase1"]["verdict"], v37["i37"]["RIO_phase1"]["reason"]) == ("cannot_judge", "project_neg_over"), \
        f"RIO 的笔记截图那一类校准判了 project_neg_over, I-37 也不判: {v37['i37']}"
    # ── 只跑几个项目, 写了 LNKT 也跳过; 篇数只能调低 ──
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "verdict", "--calib=" + line, "--projects", "LNKT_phase1,SYNA_phase1",
                                              "--max-posts", "10"])
    assert rc == 0 and set(rep["i36"]) == {"SYNA_phase1"} and rep["i36"]["SYNA_phase1"]["stopped"] == "cap" and \
        rep.get("lnkt") == "skipped_douyin" and not lnkt_tokens & set(calls), f"只跑 SYNA、调成 10 篇: {rep.get('i36')}"
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate", "--projects", "NOPE_phase9"])
    assert rc == 0 and rep["not_found"] == ["NOPE_phase9"] and rep["status"] == "nothing_to_do" and not calls
    # ── 自检没过 / 飞书开头就拒 / 读库出错 / 缺 secret / 参数不对 ──
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate"], check="failed")
    assert rc == 5 and rep["status"] == "selfcheck_failed" and "calib_line" not in rep and "classes" not in rep and not calls
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "verdict", "--calib=" + line], check="failed")
    assert rc == 5 and "i36" not in rep and not calls
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate"], refuse=True)
    _no_leak("飞书拒了", text)
    assert rc == 4 and rep["status"] == "feishu_refused" and "calib_line" not in rep and len(calls) < 40, \
        f"飞书开头就拒: {rc} {rep.get('status')} 试了 {len(calls)} 次"
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate"], check=None, refuse=True)
    _no_leak("飞书拒了 (真自检)", text)
    assert rc == 4 and rep["status"] == "feishu_refused" and len(calls) == M.HEAD_REFUSALS, \
        f"自检下载就被拒: 试满 {M.HEAD_REFUSALS} 次停、退出码 4: {rc} {rep.get('status')} 试了 {len(calls)} 次"
    rc, text, rep, calls, st = fake_run(M, w, ["--step", "calibrate"],
                                        store=FakeStore(w, boom=RuntimeError(f"{URL_CANARY} {KEY_CANARY} {TEXT_CANARY}")))
    _no_leak("读库出错", text)
    assert rc == 3 and rep["status"] == "db_error" and rep["error"] == "RuntimeError" and not calls
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = M.main(["--step", "calibrate"], env={"SUPABASE_URL": URL_CANARY})
    rep = json.loads(buf.getvalue())
    assert rc == 3 and rep["status"] == "missing_env" and "SUPABASE_SERVICE_ROLE_KEY" in rep["missing"], f"缺 secret: {rep}"
    _no_leak("缺 secret", buf.getvalue())
    for argv in (["--step", "calibrate", "--projects", "A B"], ["--step", "calibrate", "--max-posts", "1000"],
                 ["--step", "write"], ["--step", "calibrate", "--projects", "$(touch PWNED)"]):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = M.main(argv, store=FakeStore(w), download=lambda f: b"", env={})
        assert rc == 2 and "PWNED" not in buf.getvalue(), f"参数不对要退出码 2: {argv} → {rc}"
    return ("校准: 同账号不定门槛、35 篇没中才砍、LNKT 不下载; 判定: 没有 / 抄错那一行什么都不做 (退出码 0); 砍掉的不下载; 三种停法、"
            "四种结论、a / b 两道关、I-37; 自检没过 5、飞书拒 4、读库错 3、参数错 2; 输出全 ASCII、没有客户材料")


# ════════════════════════════════════════════════════════════════════
# §7 真图走一遍
# ════════════════════════════════════════════════════════════════════
@functools.lru_cache(maxsize=None)
def real_run() -> tuple:
    import cover_match as M
    imgs: dict = {}
    notes, sources = [], []
    n = [0]

    def tok(kind):
        n[0] += 1
        return f"{CANARY}{kind}{n[0]:04d}tok"

    def add(pid, atts, shots, shotcol, col="笔记配图", heic=False):
        nid = f"{CANARY}-real-{n[0]}"
        ta = []
        for im in atts:
            t = tok("A")
            imgs[t] = (enc(im, "HEIF") if heic else enc(im)), ("image/heic" if heic else "image/jpeg")
            ta.append(t)
        ts = []
        for im in shots:
            t = tok("S")
            imgs[t] = enc(im, "PNG"), "image/png"
            ts.append(t)
        notes.append({"note_id": nid, "project_id": pid, "account_id": f"{CANARY}a{n[0]}", "platform": "xiaohongshu",
                      "publish_url": f"https://www.xiaohongshu.com/explore/{CANARY}{n[0]}", "content_sha": f"{CANARY}s{n[0]}",
                      "cols": {col: [{"file_token": t, "type": imgs[t][1], "name": f"{CANARY}.jpg"} for t in ta],
                               shotcol: [{"file_token": t, "type": "image/png"} for t in ts]}})
        sources.append({"note_id": nid, "project_id": pid, "source_column": col, "n_files": len(ta)})
    for i in range(4):
        a = scene(200 + i, 0)
        add("REALR_phase1", [a], [detail(a, i), datapage(i)], "相关截图", heic=(i == 0))
    for i in range(3):
        a = scene(300 + i, 0, size=(640, 640))
        add("REALD_phase1", [a], [detail(a, 10 + i)], "发布截图")
    for i in range(3):
        a0, a1 = scene(400 + i, 0), scene(400 + i, 1)
        add("REALR_phase1", [a0, a1], [detail(a0 if i < 2 else a1, 20 + i)], "相关截图")

    class St:
        def sources(self):
            return [dict(r) for r in sources]

        def notes(self, projects):
            return [dict(r) for r in notes if r["project_id"] in projects]
    calls = []

    def download(f):
        calls.append(f["file_token"])
        return imgs[f["file_token"]][0]
    outs = []
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = M.main(["--step", "calibrate", "--workers", "2"], store=St(), download=download, env={})
    outs.append((rc, buf.getvalue()))
    line = json.loads(buf.getvalue()).get("calib_line") or ""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = M.main(["--step", "verdict", "--workers", "2", "--calib=" + line], store=St(), download=download, env={})
    outs.append((rc, buf.getvalue()))
    return tuple(outs), len(calls)


def sec7(M, c) -> str:
    (rc1, t1), (rc2, t2) = real_run()[0]
    for what, rc, t in (("校准", rc1, t1), ("判定", rc2, t2)):
        _no_leak(f"真图 {what}", t)
        assert rc == 0, f"真图 {what}: 退出码 {rc}: {t[:300]}"
    r1, r2 = json.loads(t1), json.loads(t2)
    assert r1["selfcheck"]["status"] == "ok" and r1["selfcheck"]["pages"] >= 5 and r1["selfcheck"]["copies"] >= 3, r1["selfcheck"]
    assert r1["projects"]["REALR_phase1"]["R"]["hits"] == 4 and r1["projects"]["REALD_phase1"]["D"]["hits"] == 3, \
        f"真图的单图帖都认出来 (含 HEIC): {r1['projects']}"
    assert r1["calib_line"] and r2["calib"]["line"] == r1["calib_line"]
    k = r2["i36"]["REALR_phase1"]["classes"]["R"]
    assert (k.get("first"), k.get("other")) == (2, 1), f"真图的多图帖: 两篇第 1 个、一篇第 2 个: {k}"
    return f"真解图、真比、真自检: 校准认出 7/7 篇单图帖 (含 HEIC), 判定认对 3/3 篇多图帖; 下载 {real_run()[1]} 个文件, 输出没有客户材料"


# ════════════════════════════════════════════════════════════════════
# §8 只读、不调模型
# ════════════════════════════════════════════════════════════════════
def _code(src: str) -> str:
    import ast
    tree = ast.parse(src)
    drop = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and node.body and \
                isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], "value", None), ast.Constant) and \
                isinstance(node.body[0].value.value, str):
            drop.append((node.body[0].lineno, node.body[0].end_lineno))
    lines = src.splitlines()
    for a, b in drop:
        for i in range(a - 1, b):
            lines[i] = ""
    return "\n".join(re.sub(r"#.*$", "", ln) for ln in lines)


def sec8(M, c) -> str:
    code = _code(c.src)
    for verb in (".upsert(", ".rpc(", ".storage", "execute_sql", "requests.post", "tempfile", "NamedTemporaryFile",
                 ".write_bytes(", ".write_text(", "imwrite", "to_csv", "pickle", "os.remove", "shutil"):
        assert verb not in code, f"cover_match.py 里出现了 {verb} (只读、不写盘)"
    assert not re.search(r"(?<![.\w])open\(", code), "不开任何文件 (Image.open 读的是内存里的字节)"
    for m in re.finditer(r"\.(insert|update|delete)\(", code):
        line = code[code.rfind("\n", 0, m.start()) + 1:code.find("\n", m.end())]
        assert re.search(r"\b(rep|info|out|cur|entry|res)\.update\(|\bsys\.path\.insert\(", line) and ".table(" not in line \
            and "sb." not in line, f"只许 dict 的 update 和 sys.path.insert, 不许对库: {line.strip()[:100]}"
    for m in re.finditer(r"\.save\(([^,)]*)", code):
        assert m.group(1).strip() == "buf", f"图片只许存进内存里的 buf: {m.group(0)}"
    tables = re.findall(r'\.table\("([^"]+)"\)', code)
    assert set(tables) == {"v_note_first_image_source", "notes"}, f"只读这两个: {tables}"
    for m in re.finditer(r'\.table\("[^"]+"\)\s*\.(\w+)\(', code):
        assert m.group(1) == "select", f"对表只许 select: {m.group(0)}"
    assert re.findall(r'\.schema\("(\w+)"\)', code) and set(re.findall(r'\.schema\("(\w+)"\)', code)) == {"truth_vault"}
    for w in MODEL_WORDS:
        assert w not in c.src, f"cover_match.py 里出现了 {w} (不调模型)"
    assert M.NOTE_COLS == "note_id, project_id, account_id, platform, publish_url, content_sha"
    assert set(M._KEYS.values()) == {"内容配图", "笔记配图", "图片", "笔记截图", "发布截图", "发布截图（含评论）", "相关截图"}
    assert "feishu_media.download(client, f, MAX_INPUT_BYTES, http_get=get)" in code and M.MAX_INPUT_BYTES == 48 * 1024 * 1024
    # 每秒最多 3 个请求; 429 / 5xx 退避
    lim = M.RateLimiter(3.0)
    assert abs(lim.gap - 1 / 3) < 1e-9
    seq = iter([SimpleNamespace(status_code=429, headers={"x-ogw-ratelimit-reset": "2"}, close=lambda: None),
                SimpleNamespace(status_code=503, headers={}, close=lambda: None),
                SimpleNamespace(status_code=200, headers={}, close=lambda: None)])
    slept = []
    lim.gap = 0
    got = M.polite_get(lim, base_get=lambda url, **kw: next(seq), sleep=slept.append)("u")
    assert got.status_code == 200 and slept == [2, 2], f"429 等它说的秒数、5xx 等 1/2/4 秒: {slept}"
    return "只 select truth_vault 的两个名字、不写库不写盘、没有调模型的代码; 下载走 feishu_media (48 MiB)、每秒 3 个、429 / 5xx 退避"


# ════════════════════════════════════════════════════════════════════
# §9 workflow
# ════════════════════════════════════════════════════════════════════
class Ctx:
    def __init__(self, raw: str, req: str, src: str):
        self.raw, self.req, self.src = raw, req, src
        self.wf = yaml.load(raw, Loader=LOADER)
        self.job = self.wf["jobs"]["cover-match"]
        self.steps = self.job["steps"]

    def one(self, what: str, pred) -> dict:
        got = [s for s in self.steps if pred(s)]
        assert len(got) == 1, f"{what}: 要正好一步, 找到 {len(got)} 步"
        return got[0]

    @property
    def validate(self) -> dict:
        s = self.steps[0]
        assert "PROJ_RE" in (s.get("run") or ""), "第一步不是检查输入"
        return s

    @property
    def runstep(self) -> dict:
        return self.one("跑脚本那一步", lambda s: "python cover_match.py" in (s.get("run") or ""))


def walk(node, path=""):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from walk(k, path)
            yield from walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")


def bash(script: str, *, cwd: Path, env: dict, pipefail: bool = False) -> subprocess.CompletedProcess:
    argv = ["bash", "--noprofile", "--norc", "-e"] + (["-o", "pipefail"] if pipefail else []) + ["-c", script]
    return subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)


def base_env(tmp: Path) -> dict:
    fake = tmp / "fakebin"
    if not fake.exists():
        fake.mkdir()
        os.symlink(sys.executable, fake / "python")
    return {"PATH": f"{fake}{os.pathsep}{os.environ.get('PATH', '/usr/bin:/bin')}", "HOME": str(tmp), "LC_ALL": "C.UTF-8",
            "GITHUB_REF": "refs/heads/main", "IN_STEP": "calibrate", "IN_PROJECTS": "", "IN_MAX_POSTS": "0", "IN_CALIB": ""}


def pmap(fn, items: list) -> tuple:
    with ThreadPoolExecutor(max_workers=8) as ex:
        return tuple(ex.map(fn, items))


EVIL = "cm1;$(touch PWNED)\n::error::PWNED `touch PWNED` ; rm -rf ~"
VALIDATE_CASES = [
    ("calibrate, 全部项目", {}, True, ""),
    ("verdict, 两个项目, 50 篇", {"IN_STEP": "verdict", "IN_PROJECTS": "HATHERINE_phase1,TUGE_phase1", "IN_MAX_POSTS": "50"}, True, ""),
    ("verdict, calib 里塞了命令 (这一步不看它, 也不执行、不回显)", {"IN_STEP": "verdict", "IN_CALIB": EVIL}, True, ""),
    ("不是 main", {"GITHUB_REF": "refs/heads/claude/x"}, False, "只从 main 点"),
    ("step 不认识", {"IN_STEP": "write"}, False, "step"),
    ("step 大写", {"IN_STEP": "Calibrate"}, False, "step"),
    ("step 带换行", {"IN_STEP": "calibrate\n::warning::PWNED"}, False, "step"),
    ("projects 带空格", {"IN_PROJECTS": "A_phase1, B_phase1"}, False, "projects"),
    ("projects 带命令", {"IN_PROJECTS": "$(touch PWNED)"}, False, "projects"),
    ("projects 末尾多个逗号", {"IN_PROJECTS": "A_phase1,"}, False, "projects"),
    ("projects 31 个", {"IN_PROJECTS": ",".join(f"P{i}" for i in range(31))}, False, "projects"),
    ("projects 一个代号 41 位", {"IN_PROJECTS": "A" * 41}, False, "projects"),
    ("projects 带换行", {"IN_PROJECTS": "A_phase1\n$(touch PWNED)"}, False, "projects"),
    ("max_posts 负数", {"IN_MAX_POSTS": "-1"}, False, "max_posts"),
    ("max_posts 1000", {"IN_MAX_POSTS": "1000"}, False, "max_posts"),
    ("max_posts 空", {"IN_MAX_POSTS": ""}, False, "max_posts"),
    ("max_posts 带命令", {"IN_MAX_POSTS": "5$(touch PWNED)"}, False, "max_posts"),
]


@functools.lru_cache(maxsize=None)
def validate_outcomes(script: str) -> tuple:
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        base = base_env(t)

        def one(i_case):
            i, (what, extra, _ok, _word) = i_case
            cwd = t / f"case{i}"
            cwd.mkdir()
            p = bash(script, cwd=cwd, env={**base, **extra})
            return what, p.returncode, p.stdout, (cwd / "PWNED").exists()
        return pmap(one, list(enumerate(VALIDATE_CASES)))


STUB = '''import json, os, sys
argv = sys.argv[1:]
rec = {"argv": argv, "cwd": os.getcwd(), "env": {k: bool(os.environ.get(k)) for k in
       ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "FEISHU_APP_ID", "FEISHU_APP_SECRET")}}
with open(os.environ["STUB_RECORD"], "w", encoding="utf-8") as fh:
    json.dump(rec, fh)
with open(os.environ["STUB_STDOUT"], encoding="utf-8") as fh:
    sys.stdout.write(fh.read())
sys.stderr.write(os.environ.get("STUB_STDERR", ""))
sys.exit(int(os.environ.get("STUB_RC", "0")))
'''
GOOD_LINE = "cm1;thr=D.big:0.840,D.thumb:0.900,R.big:0.872,R.thumb:threshold_too_high;orb=D:1,R:0;cut=TUGE_phase1.R:no_hit_calib;" \
            "hit=D.XIWU_phase2:30/42,R.TUGE_phase1:0/12;all=D:30/42,R:0/12;sha=0123abcd"


def report(step: str, **extra) -> str:
    return json.dumps({"tool": "cover-match", "rev": 1, "step": step, "status": "ok", **extra}, indent=1, ensure_ascii=False) + "\n"


TB_HEAD = 'Traceback (most recent call last):\n  File "x.py", line 9, in run\n    build(row)\n'
CRASHES = {"脚本崩了": "KeyError", "脚本崩了 (说明有好几行)": "ValueError", "脚本崩了 (说明里套了一个 Traceback)": "不明",
           "脚本自己 sys.exit 了一句话": "不明"}
RUN_CASES = [
    # (说明, 改哪些 env, 假脚本的退出码, stdout, stderr)
    ("校准跑完 (出校准结果那一行)", {}, 0, report("calibrate", calib_line=GOOD_LINE), "progress\n"),
    ("校准跑完, 只跑两个项目", {"IN_PROJECTS": "A_phase1,B_phase2", "IN_MAX_POSTS": "20"}, 0,
     report("calibrate", calib_line=GOOD_LINE), ""),
    ("判定跑完", {"IN_STEP": "verdict", "IN_CALIB": GOOD_LINE}, 0, report("verdict", i36={}), ""),
    ("判定: calib 里塞了命令 (原样交给脚本)", {"IN_STEP": "verdict", "IN_CALIB": EVIL}, 0,
     report("verdict", status="calib_bad", calib_problem="format"), ""),
    ("判定: 没填 calib", {"IN_STEP": "verdict"}, 0, report("verdict", status="calib_missing"), ""),
    ("参数不对", {}, 2, report("calibrate", status="bad_arguments"), ""),
    ("读库失败", {}, 3, report("calibrate", status="db_error", error="APIError"), f"{URL_CANARY} {KEY_CANARY}\n"),
    ("飞书开头就拒", {"IN_STEP": "verdict", "IN_CALIB": GOOD_LINE}, 4, report("verdict", status="feishu_refused"), ""),
    ("自检没过", {}, 5, report("calibrate", status="selfcheck_failed"), ""),
    ("脚本崩了", {}, 1, "", f"{TB_HEAD}KeyError: '{TEXT_CANARY} 客户原文'\n"),
    ("脚本崩了 (说明有好几行)", {}, 1, "", f"{TB_HEAD}ValueError: bad\n{TEXT_CANARY}Error: 客户原文\n"),
    ("脚本崩了 (说明里套了一个 Traceback)", {}, 1, "", f"{TB_HEAD}ValueError: x\nTraceback (most recent call last):\n{TEXT_CANARY}: y\n"),
    ("脚本自己 sys.exit 了一句话", {}, 1, "", f"{TEXT_CANARY} 客户原文\n"),
    ("输出里有非 ASCII", {}, 0, report("calibrate", note=f"{TEXT_CANARY} 客户原文"), ""),
    ("step 对不上", {}, 0, report("verdict"), ""),
    ("不是这个脚本的报告", {}, 0, json.dumps({"tool": "other", "step": "calibrate"}), ""),
    ("输出是空的", {}, 0, "", ""),
    ("输出不是 JSON", {}, 0, f"{TEXT_CANARY}\n", ""),
    ("校准结果那一行带了别的字符", {}, 0, report("calibrate", calib_line=f"cm1;{TEXT_CANARY} $(x)"), ""),
    ("判定那一趟冒出一行校准结果", {"IN_STEP": "verdict", "IN_CALIB": GOOD_LINE}, 0, report("verdict", calib_line=GOOD_LINE), ""),
]
GREEN = {"校准跑完 (出校准结果那一行)", "校准跑完, 只跑两个项目", "判定跑完", "判定: calib 里塞了命令 (原样交给脚本)", "判定: 没填 calib"}
CODED = {2: "参数不对 (退出码 2)", 3: "读库失败或缺 secret (退出码 3)", 4: "飞书开头就拒了下载 (退出码 4)", 5: "自检没过 (退出码 5)"}


@functools.lru_cache(maxsize=None)
def run_outcomes(script: str, step_env: tuple, workdir: str, cleanup: str) -> tuple:
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "scripts").mkdir()
        (t / "scripts" / "cover_match.py").write_text(STUB, encoding="utf-8")
        canary = {"SUPABASE_URL": URL_CANARY, "SUPABASE_SERVICE_ROLE_KEY": KEY_CANARY, "FEISHU_APP_ID": "cli_" + CANARY,
                  "FEISHU_APP_SECRET": FEISHU_CANARY}
        base = base_env(t)

        def one(i_case):
            i, (what, extra, rc, stdout, stderr) = i_case
            rt = t / f"rt{i}"
            rt.mkdir()
            summary, rec, so = t / f"summary{i}.md", t / f"record{i}.json", t / f"stdout{i}"
            summary.write_text("", encoding="utf-8")
            so.write_text(stdout, encoding="utf-8")
            env = dict(base, RUNNER_TEMP=str(rt), GITHUB_STEP_SUMMARY=str(summary), STUB_RECORD=str(rec), STUB_STDOUT=str(so),
                       STUB_STDERR=stderr, STUB_RC=str(rc), **extra)
            env.update({k: canary.get(k, f"stub-{k}") for k, _v in step_env})
            cwd = t / workdir if workdir else t
            p = bash(script, cwd=cwd, env=env, pipefail=("崩了" in what))
            got = json.loads(rec.read_text(encoding="utf-8")) if rec.exists() else None
            left = (rt / "cover-match").exists()
            c = bash(cleanup, cwd=t, env=env)
            gone = c.returncode == 0 and not (rt / "cover-match").exists()
            return what, p.returncode, p.stdout, p.stderr, summary.read_text(encoding="utf-8"), got, left, gone, \
                (cwd / "PWNED").exists() or (t / "PWNED").exists()
        return pmap(one, list(enumerate(RUN_CASES)))


def sec9(M, c) -> str:
    # 触发、输入
    assert c.wf.get("name") == NAME, f"workflow 的名字固定是 {NAME!r}: {c.wf.get('name')!r}"
    on = c.wf.get(True, c.wf.get("on"))
    assert isinstance(on, dict) and list(on) == ["workflow_dispatch"], f"只能手动点 (没有定时、push、PR): {on}"
    assert "schedule" not in c.raw and "cron" not in c.raw, "没有定时"
    ins = on["workflow_dispatch"]["inputs"]
    assert list(ins) == ["step", "projects", "max_posts", "calib"], f"输入只有 step / projects / max_posts / calib: {list(ins)}"
    assert ins["step"] == {"description": ins["step"]["description"], "required": True, "type": "choice",
                           "options": ["calibrate", "verdict"], "default": "calibrate"}, f"step: {ins['step']}"
    assert ins["max_posts"].get("default") == "0" and ins["projects"].get("default") == "" and ins["calib"].get("default") == ""
    assert "LNKT_phase1" in ins["projects"]["description"] and "只能调低" in ins["max_posts"]["description"]
    # 权限、并发、时限、secret
    assert set(c.wf) == {"name", True, "concurrency", "jobs"}, f"顶层只有 name / on / concurrency / jobs: {set(c.wf)}"
    assert c.wf["concurrency"] == {"group": "cover-match", "cancel-in-progress": False}
    groups = {}
    for p in sorted(WF.parent.glob("*.yml")):
        if p.name != WF.name:
            g = (yaml.load(p.read_text(encoding="utf-8"), Loader=LOADER) or {}).get("concurrency")
            if isinstance(g, dict):
                groups[str(g.get("group"))] = p.name
    assert "cover-match" not in groups, f"concurrency 组是它自己的, 不和 {groups.get('cover-match')} 共用 (不和夜跑共用锁)"
    assert list(c.wf["jobs"]) == ["cover-match"]
    job = c.job
    assert set(job) == {"runs-on", "timeout-minutes", "permissions", "env", "steps"}, f"job 的键: {sorted(job)}"
    assert job["runs-on"] == "ubuntu-latest" and job["timeout-minutes"] == 120 and job["permissions"] == {"contents": "read"}
    assert job["env"] == IN_ENV, f"job 的 env 只有四个输入, 没有 secret: {job['env']}"
    used = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", c.raw))
    assert used == SECRETS, f"正好夜跑的四把 (没有模型的钥匙): {sorted(used)}"
    nightly = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", (WF.parent / "daily-sync.yml").read_text(encoding="utf-8")))
    assert used <= nightly, f"不加新 secret: {sorted(used - nightly)}"
    for w in MODEL_WORDS + ("GITHUB_TOKEN", "github.token", "vars."):
        assert w not in c.raw, f"workflow 里出现了 {w}"
    assert "first_image" not in c.raw, "别的 workflow 不碰首图那两个脚本 (check_first_image.py 也钉着)"
    r = c.runstep
    with_secrets = [s.get("name") or s.get("uses") for s in c.steps if "secrets." in json.dumps(s, ensure_ascii=False)]
    assert with_secrets == [r.get("name")] and r.get("env") == RUN_ENV, f"secret 只在跑脚本那一步: {with_secrets} {r.get('env')}"
    # 表达式只在 env 里; 第一步是检查输入
    for where, text in walk(c.wf):
        if "${{" not in text:
            continue
        if where.startswith(".jobs.cover-match.env."):
            assert text == IN_ENV.get(where.rsplit(".", 1)[1]), f"{where}: {text}"
        else:
            assert re.fullmatch(r"\$\{\{ secrets\.[A-Z0-9_]+ \}\}", text) and \
                where.startswith(f".jobs.cover-match.steps[{c.steps.index(r)}].env."), f"表达式不许出现在 {where}: {text[:80]!r}"
    assert "github.event.inputs" not in c.raw
    v = c.validate
    assert set(v) == {"name", "timeout-minutes", "run"} and c.steps.index(v) == 0, f"检查输入是第一步、不换 shell: {sorted(v)}"
    assert "IN_CALIB" not in v["run"], "calib 不在 shell 里查 (查错了要退出码 0, 由脚本查)"
    for s in c.steps[:-1]:
        assert "if" not in s and "continue-on-error" not in s, f"{s.get('name') or s.get('uses')}: 只有最后删输出那一步带 if"
    for what, rc, stdout, pwned in validate_outcomes(v["run"]):
        _w, _e, ok, word = next(x for x in VALIDATE_CASES if x[0] == what)
        assert not pwned and "PWNED" not in stdout, f"{what}: 输入里的命令被执行了, 或坏输入原样回显了: {stdout!r}"
        if ok:
            assert rc == 0 and "输入查过了" in stdout and "::error::" not in stdout, f"{what}: 该过, 退出码 {rc}: {stdout!r}"
        else:
            assert rc != 0 and "::error::" in stdout and word in stdout, f"{what}: 该停 (要有「{word}」), 退出码 {rc}: {stdout!r}"
    # 跑脚本那一步
    assert r.get("working-directory") == "scripts" and set(r) == {"name", "timeout-minutes", "working-directory", "env", "run"}
    assert isinstance(r["timeout-minutes"], int) and r["timeout-minutes"] < job["timeout-minutes"]
    lines = [ln.strip() for ln in r["run"].splitlines()]
    assert lines[0] == f'CM="{OUT_ROOT}"' and [ln for ln in lines if "cover_match.py" in ln] == [RUN_LINE], "调脚本那一行原样钉着"
    assert 'if [ "$IN_STEP" = "verdict" ]; then ARGS+=("--calib=$IN_CALIB"); fi' in lines, "calib 加引号原样交给脚本"
    assert sum(ln.count("IN_CALIB") for ln in lines) == 1, "calib 在这一步里只出现在交给脚本那一处 (不回显)"
    for what, rc, stdout, stderr, summ, rec, left, gone, pwned in run_outcomes(
            r["run"], tuple(sorted(r["env"].items())), r["working-directory"], c.steps[-1].get("run", "")):
        _w, extra, want_rc, so, se = next(x for x in RUN_CASES if x[0] == what)
        step = extra.get("IN_STEP", "calibrate")
        everything = stdout + stderr + summ
        for bad in (URL_CANARY, KEY_CANARY, FEISHU_CANARY, TEXT_CANARY, "客户原文", "PWNED", "progress"):
            assert bad not in everything, f"{what}: 日志或 Summary 里出现了 {bad!r}"
        assert not pwned, f"{what}: calib 里的命令被执行了"
        first = summ.splitlines()[0] if summ.strip() else ""
        assert first == f"### cover-match · {step} · {extra.get('IN_PROJECTS') or '全部项目'}", f"{what}: Summary 第一行: {first!r}"
        assert rec is not None and rec["env"] == {k: True for k in sorted(SECRETS)} and Path(rec["cwd"]).name == "scripts"
        want_argv = ["--step", step, "--max-posts", extra.get("IN_MAX_POSTS", "0")]
        if extra.get("IN_PROJECTS"):
            want_argv += ["--projects", extra["IN_PROJECTS"]]
        if step == "verdict":
            want_argv += ["--calib=" + extra.get("IN_CALIB", "")]
        assert rec["argv"] == want_argv, f"{what}: 传给脚本的参数 {rec['argv']}, 要 {want_argv}"
        assert left and gone, f"{what}: 跑完 $RUNNER_TEMP 下的目录在 ({left}), 删输出那一步之后没了 ({gone})"
        printed = so.strip() and what in GREEN | {"参数不对", "读库失败", "飞书开头就拒", "自检没过"}
        if what in GREEN:
            assert rc == 0 and "::error::" not in stdout, f"{what}: 该绿, 退出码 {rc}: {stdout!r}"
        elif want_rc in CODED:
            assert rc == want_rc and f"::error::{CODED[want_rc]}" in stdout and CODED[want_rc] in summ, f"{what}: {rc} {stdout!r}"
        elif what in CRASHES:
            exc = CRASHES[what]
            assert rc == 1 and f"(退出码 1, 异常 {exc})" in summ, f"{what}: 只打异常类型 ({exc}): {rc} {summ!r}"
        else:
            assert rc == 1 and "一个字都不打出来" in summ and "```" not in summ, f"{what}: 该红、一个字不打: {rc} {summ!r}"
        if printed:
            assert so in stdout and f"```json\n{so}```" in summ, f"{what}: 报告原样进日志和 Summary 的代码块"
        else:
            assert "```" not in summ and '"tool"' not in stdout, f"{what}: 不该打报告"
        has_cal = "**校准结果**" in summ
        assert has_cal == (what in ("校准跑完 (出校准结果那一行)", "校准跑完, 只跑两个项目")), f"{what}: 校准结果那一块"
        if has_cal:
            assert f"```\n{GOOD_LINE}\n```" in summ, f"{what}: 校准结果那一行单独一个代码块, 原样"
        if step == "verdict":
            assert EVIL not in summ and "touch" not in everything, f"{what}: calib 原样回显了"
    return (f"只有手动触发、四个输入、只读权限、自己的组、120 分钟; secret 正好夜跑的四把、只在跑脚本那一步; 原样跑 {len(VALIDATE_CASES)} 种输入、"
            f"垫假脚本原样跑 {len(RUN_CASES)} 种 (calib 原样交给脚本不展开、校准结果单独一块、各退出码、崩了只打异常类型)")


def sec9b(M, c) -> str:
    seq = [s.get("name") or s.get("uses") for s in c.steps]
    assert seq == STEP_SEQ, f"整个 job 钉成这六步、这个次序: {seq}"
    ir, last_i = c.steps.index(c.runstep), len(c.steps) - 1
    for where, text in walk(c.wf):
        if re.fullmatch(r"\.jobs\.cover-match\.steps\[\d+\]\.name", where):
            continue
        for ln in text.splitlines():
            if not OUT_WORDS.search(ln):
                continue
            if where == f".jobs.cover-match.steps[{ir}].run":
                assert ln.strip() in CM_LINES, f"跑脚本那一步多了一行碰输出目录: {ln.strip()[:100]!r}"
            else:
                assert where == f".jobs.cover-match.steps[{last_i}].run" and text == CLEANUP, f"{where} 碰了输出目录: {ln.strip()[:100]!r}"
    last = c.steps[-1]
    assert re.sub(r"\s+", "", str(last.get("if"))) == "always()" and last.get("run") == CLEANUP and \
        set(last) == {"name", "if", "timeout-minutes", "run"}, f"最后一步 always() 删 {OUT_ROOT}: {last}"
    uses = [s.get("uses") for s in c.steps if s.get("uses")]
    assert uses == ["actions/checkout@v4", "actions/setup-python@v5"], f"只用 checkout 和 setup-python (不传 artifact、不用 cache): {uses}"
    co = c.steps[1]
    assert co == {"uses": "actions/checkout@v4", "with": {"persist-credentials": False}}, f"checkout 不留凭证: {co}"
    sp = c.steps[2]
    assert sp == {"uses": "actions/setup-python@v5", "with": {"python-version": "3.11"}}, f"setup-python 不开 cache: {sp}"
    inst = c.steps[3]
    assert inst.get("run") == INSTALL and set(inst) == {"name", "timeout-minutes", "run"}, f"装依赖: {inst}"
    runs = "\n".join(s.get("run") or "" for s in c.steps)
    for bad in ("GITHUB_ENV", "GITHUB_OUTPUT", "GITHUB_PATH", "git ", "eval ", "curl ", "upload-artifact", "actions/cache",
                "set -x", "<<"):
        assert bad not in runs, f"run 里出现了 {bad!r}"
    return "六步钉死; 输出目录只在钉死的几行里碰、最后 always() 删; 只有 checkout (不留凭证) / setup-python (不开 cache); 不写 GITHUB_ENV"


# ════════════════════════════════════════════════════════════════════
# §10 依赖、§11 登记
# ════════════════════════════════════════════════════════════════════
def sec10(M, c) -> str:
    lines = [ln.strip() for ln in c.req.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    assert lines[0] == "-r requirements-first-image.txt", f"第一行是首图那份 (原样拿过来): {lines[:1]}"
    pins = {}
    for ln in lines[1:]:
        m = re.fullmatch(r"([A-Za-z0-9_.-]+)==([0-9][0-9A-Za-z.]*)", ln)
        assert m, f"别的每一行都钉死成 名字==版本: {ln!r}"
        pins[m.group(1).lower()] = m.group(2)
    assert set(pins) == {"opencv-python-headless", "numpy"}, f"只多 opencv-python-headless 和 numpy 两行: {sorted(pins)}"
    lock = LOCK.read_text(encoding="utf-8").lower()
    for name in ("opencv", "numpy", "pillow"):
        assert name not in lock, f"夜跑的 lock 不动 (里面不该有 {name})"
    first = (HERE / "requirements-first-image.txt").read_text(encoding="utf-8")
    assert "opencv" not in first.lower() and "numpy" not in first.lower(), "首图每晚装的那份不动"
    return f"首图那份 + opencv-python-headless=={pins['opencv-python-headless']} + numpy=={pins['numpy']}; 夜跑的 lock、首图那份都没动"


def sec11(M, c) -> str:
    risks = RISKS.read_text(encoding="utf-8")
    sec = re.search(r"### R-032 .*?(?=\n### R-|\Z)", risks, re.S)
    assert sec, "RISKS.md 里找不到 R-032"
    for first_cell in ("| `SUPABASE_SERVICE_ROLE_KEY`", "| `FEISHU_APP_ID` / `FEISHU_APP_SECRET`"):
        row = next((ln for ln in sec.group(0).splitlines() if ln.startswith(first_cell)), "")
        assert re.search(r"(?<![\w-])cover-match(?![\w-])", row.split("|")[2] if row else ""), \
            f"R-032 矩阵里 {first_cell} 那一行的 TV Actions 格要写 cover-match"
    assert "TV Actions 12 个" in sec.group(0) and "(12 个 workflow" in sec.group(0), "R-032 的数要跟着改成 12 个 workflow"
    ci = CI.read_text(encoding="utf-8")
    assert "check_cover_match.py" in ci and "scripts/cover_match.py \\" in ci and "scripts/check_cover_match.py \\" in ci, \
        "ci.yml 的 python job 要跑这个守卫、py_compile 要带上两个文件"
    assert "requirements-cover-match.txt" in ci, "ci.yml 那一步要装这份依赖"
    doc = DOC.read_text(encoding="utf-8")
    m = re.search(r"\n## 10\. 怎么跑\n(.*?)(?=\n## |\Z)", doc, re.S)
    assert m, "docs/36 要有「## 10. 怎么跑」那一节"
    for needle in ("cover-match.yml", "calibrate", "verdict", "calib_missing", "calib_bad", "校准结果", "check_cover_match.py",
                   "skipped_douyin", "decided_60", "no_hit_30", "own_image", "退出码"):
        assert needle in m.group(1), f"docs/36「怎么跑」里没写 {needle}"
    head = c.raw.split("\nname:", 1)[0]
    for needle in ("docs/36-cover-match.md", "scripts/check_cover_match.py", "只能手动点, 没有定时", "不传任何模型的钥匙",
                   "不加新 secret", "库只读", "只出计数", "calib_missing / calib_bad", "退出码 0", "01:00–08:00 UTC", "LNKT_phase1",
                   "退出码: 0", "2 参数不对", "3 读库失败", "4 飞书开头就拒", "5 自检没过"):
        assert needle in head, f"文件头注释里没写 {needle}"
    return "R-032 两行写了 cover-match、轮换写 12 个; ci.yml 接了守卫和依赖; docs/36 有「怎么跑」; 文件头写了要紧的几句"


SECTIONS = [(1, sec1), (2, sec2), (3, sec3), (4, sec4), (5, sec5), (6, sec6), (7, sec7), (8, sec8), (9, sec9), (90, sec9b),
            (10, sec10), (11, sec11)]
SLOW = {1, 7}


def check(raw: str, req: str, src: str, M=None, only=None) -> tuple[list[str], list[str]]:
    try:
        c = Ctx(raw, req, src)
    except Exception as e:  # noqa: BLE001
        return [f"§0 workflow 读不了: {type(e).__name__}: {e}"], []
    if M is None:
        import cover_match as M
    fails, oks = [], []
    for n, fn in SECTIONS:
        if only is not None and n not in only:
            continue
        label = "9" if n == 90 else str(n)
        try:
            oks.append(f"§{label} {fn(M, c)}")
        except AssertionError as e:
            fails.append(f"§{label} {e}")
        except Exception as e:  # noqa: BLE001
            fails.append(f"§{label} {type(e).__name__}: {e}")
    return fails, oks


# ── 反证: 改坏一处, 那一节必须红 ────────────────────────────────────────────────────────────────────
RUN_HEAD = '      - name: "跑 cover_match.py (只读; 只出计数)"\n        timeout-minutes: 110\n'
PRINTED = '          if [ "$ok" = true ]; then cat "$CM/report.json"; fi\n'
CLEAN_NOTE = "      # 报告和 stderr (崩了的时候里面可能有数据里的字)"
MUTATIONS = [
    # (说明, 改哪份 (wf / req / src), 原文, 改成, 原文出现几次 (写死的数), 该红的那一节)
    ("门槛下限 0.80 → 0.70", "src", "FLOOR = 0.80 ", "FLOOR = 0.70 ", 1, 3),
    ("门槛取最高分 (不是第二高)", "src", "base = s[1] if len(s) >= MIN_NEG_PAIRS else s[0]", "base = s[0]", 1, 3),
    ("封顶 0.95 → 0.99", "src", "CAP = 0.95 ", "CAP = 0.99 ", 1, 3),
    ("满 300 对 → 满 100 对", "src", "MIN_NEG_PAIRS = 300 ", "MIN_NEG_PAIRS = 100 ", 1, 3),
    ("项目自己那一组只看对数", "src", "return n_over > PROJECT_NEG_MAX or (n_pairs > 0 and n_over / n_pairs > PROJECT_NEG_SHARE)",
     "return n_over > PROJECT_NEG_MAX", 1, 3),
    ("挨着门槛的放到两成", "src", "BAND_BELOW, BAND_ABOVE, BAND_SHARE = 0.10, 0.05, 0.10", "BAND_BELOW, BAND_ABOVE, BAND_SHARE = 0.10, 0.05, 0.20", 1, 3),
    ("单图帖用点估计砍 (命中率 < 10%)", "src", "return compared > 0 and wilson(hits, compared)[1] < NO_HIT_UPPER",
     "return compared > 0 and hits / compared < NO_HIT_UPPER", 1, 3),
    ("兜底在反例上过了门槛也照用", "src", "            return False\n    return True\n\n\ndef gate_a", "            pass\n    return True\n\n\ndef gate_a", 1, 3),
    ("拉开 0.10 → 0.05", "src", "SEP = 0.10 ", "SEP = 0.05 ", 1, 2),
    ("self_copy 不看宽高比", "src", "return implied >= SELF_COPY_SCALE and abs(shot_aspect - att_aspect) <= SELF_COPY_ASPECT * att_aspect",
     "return implied >= SELF_COPY_SCALE", 1, 2),
    ("self_copy 当成证据", "src", '    rs = [r for r in results if not r.startswith("self_copy")]\n', "    rs = [r.replace('self_copy_phone', 'first').replace('self_copy', 'first') for r in results]\n", 1, 2),
    ("ORB 不看兜底能不能用", "src", '        if via == "orb" and not orb_ok:\n            break\n', "", 1, 2),
    ("先判小图一档", "src", 'for via in ("big", "thumb", "orb"):', 'for via in ("thumb", "big", "orb"):', 1, 2),
    ("判出来 20 → 15 篇", "src", "DECIDED_MIN = 20 ", "DECIDED_MIN = 15 ", 1, 4),
    ("下界 0.80 → 0.75", "src", "FIRST_LOWER = 0.80 ", "FIRST_LOWER = 0.75 ", 1, 4),
    ("a 那道关 0.7 → 0.5", "src", "ATTACH_RATIO = 0.7 ", "ATTACH_RATIO = 0.5 ", 1, 4),
    ("同篇第二名 2% → 5%", "src", "SIBLING_SHARE = 0.02 ", "SIBLING_SHARE = 0.05 ", 1, 4),
    ("同篇第二名提完不封顶", "src", "    if new > CAP:\n        return None, info\n    return new, info", "    return new, info", 1, 4),
    ("neg_drift 只看比例", "src", "return n_over > NEG_DRIFT_MAX and n_pairs > 0", "return n_pairs > 0", 1, 4),
    ("I-37 的下界 0.50 → 0.40", "src", "I37_MIN, I37_LOWER, I37_UPPER, I37_SELF_SHARE = 30, 0.50, 0.20, 0.20",
     "I37_MIN, I37_LOWER, I37_UPPER, I37_SELF_SHARE = 30, 0.40, 0.20, 0.20", 1, 4),
    ("判出来 60 → 80 才停", "src", "STOP_DECIDED = 60 ", "STOP_DECIDED = 80 ", 1, 4),
    ("头 30 篇没对上不停", "src", "    if compared >= NO_HIT_FIRST and matched == 0:\n        return \"no_hit_30\"\n", "", 1, 4),
    ("校验码不核", "src", "    if _digest(body) != m.group(6):\n        return None, CALIB_BAD, \"checksum\"\n", "", 1, 5),
    ("门槛不查范围", "src", "            if not (FLOOR <= f <= CAP):\n", "            if False:\n", 1, 5),
    ("合计不核", "src", "        if s != tot[c]:\n            return None, CALIB_BAD, \"inconsistent\"\n", "", 1, 5),
    ("同账号的对子也定门槛", "src", '        clean = [n for n in negs if not n["same_account"]]\n        same = [n for n in negs if n["same_account"]]',
     '        clean = list(negs)\n        same = [n for n in negs if n["same_account"]]', 1, 6),
    ("LNKT 不跳过", "src", '        if pid == LNKT or platform == "douyin":', '        if False:', 1, 6),
    ("calib 抄错了照样往下跑", "src", "        if calib is None:\n            rep.update(", "        if calib is None and False:\n            rep.update(", 1, 6),
    ("I-37 不看校准砍掉的那一类", "src", "        if bad37[\"D\"] or cut37:", "        if bad37[\"D\"]:", 1, 6),
    ("砍掉的项目照样下载", "src", '            why = calib["cut"].get((pid, p.cls)) or class_reason(calib, p.cls)',
     '            why = class_reason(calib, p.cls)', 1, 6),
    ("报告里带上 note_id", "src", '    rep["posts_in_scope"] = len(posts)', '    rep["posts_in_scope"] = [p.note_id for p in posts][:3]', 1, 6),
    ("读库出错带上报错正文", "src", '"error": type(exc).__name__[:40],', '"error": str(exc)[:200],', 1, 6),
    ("自检被拒了还接着试", "src", "        except Abort:               # 飞书开头就拒", "        except ZeroDivisionError:  # 飞书开头就拒", 1, 6),
    ("自检没过照样判", "src", '    if sc["status"] == "failed" or run.abort:\n        return {"selfcheck": sc}\n\n    def work(pid',
     '    if run.abort:\n        return {"selfcheck": sc}\n\n    def work(pid', 1, 6),
    ("同篇第二名那道关没接上", "src", "            new, sinfo = sibling_gate(sibs, t)", "            new, sinfo = t, {}", 1, 6),
    ("I-37 把 self_copy 算成露出来", "src", '    if "self_copy" in results:\n        return "self_copy"\n', '    if "self_copy" in results:\n        return "exposed"\n', 1, 6),
    ("往库里写", "src", '        return fetch_all_pages(q, order_by="note_id")\n\n    def notes',
     '        self.sb.schema("truth_vault").table("notes").update({"x": 1})\n        return fetch_all_pages(q, order_by="note_id")\n\n    def notes', 1, 8),
    ("顺手调一下模型 (函数里才 import, 载得进来)", "src", "\nHERE = Path(__file__).resolve().parent\n",
     "\nHERE = Path(__file__).resolve().parent\n\n\ndef _ask(prompt):\n    from annotate_essence_pass import call_claude\n"
     "    return call_claude(prompt, 'm')\n\n\n", 1, 8),
    ("不退避", "src", "                sleep(wait)\n", "", 1, 8),
    ("加一个定时", "wf", "on:\n  workflow_dispatch:\n", "on:\n  schedule:\n    - cron: '17 3 * * *'\n  workflow_dispatch:\n", 1, 9),
    ("加一个模型的钥匙", "wf", "          FEISHU_APP_SECRET: ${{ secrets.FEISHU_APP_SECRET }}\n",
     "          FEISHU_APP_SECRET: ${{ secrets.FEISHU_APP_SECRET }}\n          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}\n", 1, 9),
    ("secret 挪到 job 的 env", "wf", "      IN_CALIB: ${{ inputs.calib }}\n",
     "      IN_CALIB: ${{ inputs.calib }}\n      SUPABASE_SERVICE_ROLE_KEY: ${{ secrets.SUPABASE_SERVICE_ROLE_KEY }}\n", 1, 9),
    ("权限放宽", "wf", "    permissions:\n      contents: read\n", "    permissions:\n      contents: write\n", 1, 9),
    ("和夜跑共用一个组", "wf", "  group: cover-match\n", "  group: daily-sync\n", 1, 9),
    ("calib 拼进 run", "wf", 'then ARGS+=("--calib=$IN_CALIB"); fi', 'then ARGS+=("--calib=${{ inputs.calib }}"); fi', 1, 9),
    ("calib 不加引号", "wf", 'then ARGS+=("--calib=$IN_CALIB"); fi', "then ARGS+=(--calib=$IN_CALIB); fi", 1, 9),
    ("calib 在第一步里回显", "wf", '          echo "输入查过了: step=$IN_STEP"', '          echo "输入查过了: step=$IN_STEP calib=$IN_CALIB"', 1, 9),
    ("projects 的正则放宽", "wf", "PROJ_RE='^([A-Za-z0-9_]{1,40}(,[A-Za-z0-9_]{1,40}){0,29})?$'", "PROJ_RE='^.*$'", 1, 9),
    ("max_posts 的正则不锚尾", "wf", "N_RE='^[0-9]{1,3}$'", "N_RE='^[0-9]{1,3}'", 1, 9),
    ("不查是不是 main", "wf",
     '          [ "$GITHUB_REF" = "refs/heads/main" ] || { echo "::error::只从 main 点 (合进 main 的这份 workflow 才算审过), 这次是 $GITHUB_REF"; exit 1; }\n',
     "", 1, 9),
    ("stderr 打进日志", "wf", PRINTED, PRINTED + '          cat "$CM/stderr.txt"\n', 1, 9),
    ("不查 ASCII", "wf", "if t.isascii() and t.strip() else None", "if t.strip() else None", 1, 9),
    ("校准结果那一行不查字符", "wf", 're.fullmatch(r"cm1;[A-Za-z0-9_.,:;/=]{1,4000}", c) is not None', "True", 1, 9),
    ("非 0 也不红", "wf", 'then echo "::error::$HINT"; exit "$rc"; fi', 'then echo "::error::$HINT"; fi', 1, 9),
    ("崩了的异常名不看像不像异常", "wf", "(Error|Exception|Exit|Interrupt|Timeout)(:|$)'", "(:|$)'", 1, 9),
    ("退出码 5 的说明写错", "wf", '5) HINT="自检没过', '5) HINT="出错了', 1, 9),
    ("输出目录挪进仓库", "wf", f'CM="{OUT_ROOT}"', 'CM="$GITHUB_WORKSPACE/cover-match"', 1, 9),
    ("删输出不是 always()", "wf", "        if: always()\n", "", 1, 90),
    ("多一步把报告传成 artifact", "wf", CLEAN_NOTE,
     "      - uses: actions/upload-artifact@v4\n        with:\n          name: x\n          path: x\n" + CLEAN_NOTE, 1, 90),
    ("setup-python 开 cache", "wf", '          python-version: "3.11"\n', '          python-version: "3.11"\n          cache: pip\n', 1, 90),
    ("checkout 留凭证", "wf", "          persist-credentials: false\n", "          persist-credentials: true\n", 1, 90),
    ("跑脚本那一步多一行 ls 输出目录", "wf", PRINTED, PRINTED + '          ls -la "$CM"\n', 1, 90),
    ("往 GITHUB_ENV 写", "wf", '          echo "输入查过了:', '          echo "S=$IN_STEP" >> "$GITHUB_ENV"\n          echo "输入查过了:', 1, 90),
    ("装依赖只装一半", "wf", "run: pip install -r scripts/requirements.lock -r scripts/requirements-cover-match.txt",
     "run: pip install -r scripts/requirements-cover-match.txt", 1, 90),
    ("opencv 不钉死", "req", "opencv-python-headless==4.14.0.94\n", "opencv-python-headless>=4.10\n", 1, 10),
    ("numpy 不钉死", "req", "numpy==2.4.6\n", "numpy\n", 1, 10),
    ("不带首图那份", "req", "-r requirements-first-image.txt\n", "Pillow==12.3.0\n", 1, 10),
    ("文件头不说不传模型的钥匙", "wf", "不传任何模型的钥匙", "不传别的钥匙", 1, 11),
    ("文件头不说什么时候点", "wf", "约 01:00–08:00 UTC", "随时", 1, 11),
]


def selftest(raw: str, req: str, src: str) -> int:
    base, _ = check(raw, req, src, only={n for n, _f in SECTIONS} - SLOW)
    if base:
        print("❌ selftest: 本仓本身就不过, 先修本仓:\n  " + "\n  ".join(base))
        return 1
    bad = 0

    def one(i_mut):
        i, (what, target, old, new, n, want) = i_mut
        text = {"wf": raw, "req": req, "src": src}[target]
        got_n = text.count(old)
        if got_n != n:
            return f"  ❌ 反证「{what}」的原文在 {target} 里出现 {got_n} 次, 要 {n} 次: 原文改了就把反证一起改"
        mut = text.replace(old, new)
        label = "9" if want == 90 else str(want)
        try:
            M = _load(mut, f"m{i}") if target == "src" else None
        except Exception as e:  # noqa: BLE001 — 改坏了载不进来也算红 (但要红在该红的那一节: 这里不算)
            return f"  ❌ 反证「{what}」改完载不进来: {type(e).__name__}"
        fails, _ = check(mut if target == "wf" else raw, mut if target == "req" else req, mut if target == "src" else src,
                         M=M, only={want})
        if any(f.startswith(f"§{label} ") for f in fails):
            return f"  ✓ 反证红了: {what} (§{label})"
        return f"  ❌ 反证没红: {what} (要 §{label}, 实际 {fails or '全过'})"
    for line in map(one, list(enumerate(MUTATIONS))):
        print(line)
        bad += line.startswith("  ❌")
    if bad:
        print(f"❌ selftest: {bad} 条反证没红")
        return 1
    print(f"✅ cover-match selftest: {len(MUTATIONS)} 条反证都红了")
    return 0


def main(argv: list[str]) -> int:
    raw = WF.read_text(encoding="utf-8")
    req = REQ.read_text(encoding="utf-8")
    src = SCRIPT.read_text(encoding="utf-8")
    if "--selftest" not in argv:
        fails, oks = check(raw, req, src)
        for line in oks:
            print(f"  {line} ✓")
        for f in fails:
            print(f"  ❌ {f}")
        if fails:
            print(f"❌ check_cover_match: {len(fails)} 节不过")
            return 1
        print(f"check_cover_match: {len(SECTIONS)} 节全过")
    return selftest(raw, req, src)   # 反证每次都跑 (CI 只调一行)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
