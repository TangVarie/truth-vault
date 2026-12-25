#!/usr/bin/env python3
"""多图帖封面比对 (I-36 / I-37, D-187; scripts/cover_match.py + .github/workflows/cover-match.yml) 的守卫。
不连库、不联网: 图全是 Pillow 现画的合成图, 库和飞书换成假的; workflow 的 bash 原样抠出来跑, 钥匙和地址都是合成的金丝雀。

  §1 比法 (真算法, 合成图): 认对 (first)、划到第 2 张 (other)、认错 (no_page)、拉不开 (ambiguous)、左右翻转不过门槛、低纹理不比、
     截图就是图本身 (self_copy; 手机屏比例的另记; 四边各裁 6% 的也认)、数据页角上的小图 (thumb 一档, 小到屏宽 11%)、宫格里屏宽
     24% 的封面 (还在大图一档)、1:3 的长图附件、EXIF 方向、HEIC、只露一半的靠 ORB 兜底 (兜底关了就不认)、转了 10° 的不认、
     没有封面的数据页不认
  §2 判一张截图、一篇帖 (纯函数): 大图一档先判, 判不出才小图、再 ORB; 过了门槛还要拉开 0.10; self_copy 要过门槛、宽高比对上,
     看的是最高分那个附件本身 (同分取次序靠前的, 缺了附件时、小图一档也是), 先于拉开、先于缺附件判 (三档都是; 手机屏比例看
     附件的宽高比, 第 2 个附件是手机屏比例的也是; 缺了附件时照样要显示宽 ≥ 0.95); 缺了附件的三档都记 ambiguous_missing,
     谁都没过门槛记 no_page_missing; 一篇帖几张截图怎么合
     (ambiguous_missing 当 ambiguous, no_page_missing 当 no_page); I-37 的两种数 (缺了附件说不上的记 missing_att, 排在 self_copy
     前面); 离门槛多远 (self_copy 那样的截图不算)
  §3 门槛和校准的关: 第二高分 + 0.05 (满 300 对) / 最高分 + 0.05 (不满) / 下限 0.80 / 高过 0.95 判不了 / 一对没有判不了; 每个项目
     自己那一组 (超过 1 对或超过 2%); 「应该对上」挨着门槛的超过一成; 兜底在反例上过了门槛就不用兜底; 单图帖 35 篇一篇没中才砍、
     34 篇不砍; 反例过没过门槛: 兜底开着时兜底的分数过了它那一档的门槛也算 (关着不算、那一档判不了不算), 兜底能用时开不开它
     数出来一样 (随机反例核); 反例的兜底分数每一档一条 (B 帖几个附件里那一档最高的), 每一条按自己那一档的门槛 (兜底能不能用
     也是; 老的单独一条也认)
  §4 判定的关: 第一个附件是封面的边界 (20/20、24/25、29/30、55/60 过, 19/20、27/30、45/50 不过; 上界 < 0.50; 不到 20 篇);
     多图帖对上比例那道关 (a); 同篇第二名那道关 (b: 超过 2% 才提, 提过 0.95 判不了); 判定那一趟自己配的反例 (neg_drift);
     I-37 的边界; 三种停法 (判出来 60 / 抽满 150 / 头 30 篇一篇没对上)
  §5 「校准结果」一行: 出了能原样读回; 改一个数、校验码不对、门槛在 0.80–0.95 之外、合计对不上、格式不对、塞了命令和换行 → calib_bad;
     空的 → calib_missing
  §6 整趟 (假库、假飞书、假分数, 走 main()): 校准: 同账号的对子单独数、不定门槛; 单图帖少的不砍、35 篇没中的砍; LNKT 和别的抖音帖
     一个文件都不下载; 同发布链接只取一篇; 专门截图列优先; 附件、截图只取前 6 个; 每类每项目 60 篇、I-37 100 篇、max_posts 只能调低;
     判定: verdict 没有这一行 / 抄错了 → 什么都不读、不下载、退出码 0; 砍掉的项目、没校准的项目、I-37 里笔记截图那一类判不了的
     都不下载; 三种停法、四种结论、两道关、同篇第二名把门槛提上去; I-37; 第 2 个附件下载失败、是视频、比的时候出错的多图帖
     记 ambiguous、不算判出来、不让早停, I-37 里记 missing_att、不进分母 (谁都没过门槛的也是; 相关截图的旁证一样); 8 个附件的帖
     第 7、8 个不下载、算缺了, 第 1 个再高也只算 ambiguous (I-36 的 SYNK; I-37 的 TXQ 记 missing_att, 旁证也是); 附件全是纹理
     太少的记 low_texture、不进 compared (I-36、I-37); 校准时唯一那一对比的时候出错的单图帖记 low_texture、不进 compared 和命中数
     (34 篇没中的项目不因为它凑满 35 篇被砍); 撞了时限 → incomplete; 自检没过 → 退出码 5、什么都不判;
     飞书开头就拒 → 4; 读库出错 → 3 (不带报错正文); 参数不对 → 2; 输出是全 ASCII 的 JSON, 里面没有 note_id、file_token、文件名、
     链接、account_id、正文指纹
     (同一节第二部分, 直接喂数): 「不该对上」不配的几种对子 (同链接、同指纹、同一张图; 账号空的不算同账号); 校准、判定里各道关
     接没接上 (分类定门槛、挨着门槛、兜底能不能用、self_copy 不算命中、no_hit_calib 只砍相关截图、判定用提过的门槛、同篇第二名
     两档分开、sibling_too_close、neg_drift 挡 I-36 和 I-37、同账号不算 neg_drift、相关截图只当旁证; I-37 篇数够的时候 missing_att
     不进分子、不进 self_copy 的占比、不进分母 (撞了时限也不进), self_copy_phone 进分母; 旁证用相关截图那一类的门槛和兜底设置、
     只看相关截图); 反例碰上缺的附件 (None) 不崩; 一个文件出错不让整趟崩; 纹理太少的附件不算缺了对手; 7 个附件的帖
     (build_posts → Run.fetch) 只下载前 6 个、第 7 个补 None、算缺了;
     截图的形状 (太细、太扁、太小 → bad_shape; 长截图只留最上面); 只认 JPEG / PNG / WEBP / GIF; 兜底开着的类, 校准的同账号那一数、
     判定那一趟的 neg_drift (Codex 的探针: 30 篇只有兜底认出来的 first + 30 对兜底 0.99 的反例) 都算兜底过门槛的, 关着都不算;
     B 帖两个附件兜底落在两档 (真走 Run.neg_pairs: 大图一档 0.90 没过 0.95、小图一档 0.88 过了 0.85) 也算过门槛, 30 篇只有兜底
     认出来的 first + 30 对这样的反例 → neg_drift; 兜底不能用的类, 每个项目自己那一组不看兜底 (只有兜底过门槛的不砍);
     neg_drift 按抄进来的门槛数 (同篇第二名提过的不算: 落在两个门槛中间的照样数);
     128×640 的图原样当截图 (真解图、真比): self_copy 用截之前的宽高比 5.0 (比的还是截下来的那一段), 记 self_copy_phone;
     EXIF 方向 6 存的 800×600 JPEG 原样当截图: 宽高比按摆正之后的 1.333, 记 self_copy
  §7 真图走一遍 (真解图、真比、真自检, 假库和假飞书): 校准 → 抄「校准结果」→ 判定; 输出里没有客户材料
     (同一节第二部分): 真的自检真的会红: 解图不按 EXIF 摆正、翻转了也对得上 → 自检没过、退出码 5、什么都不判
  §8 只读、不调模型: 脚本里没有写库的动词、只 select 两个名字、没有调模型的代码和钥匙、不往盘上写
  §9 workflow: 只有手动触发 (没有定时); 输入、权限、并发、时限; secret 正好是夜跑的四把、只给跑脚本那一步 (没有模型的钥匙);
     输入只经 env, 第一步 (在任何 checkout 之前) 原样跑一遍各种输入; 跑脚本那一步垫假脚本原样跑 (校准结果那一行、calib 原样交给脚本
     不展开、各退出码、崩了只打异常类型、输出不对一个字不打、钥匙和 stderr 不出); 六步钉死、always() 删输出、不传 artifact、不用 cache
  §10 依赖: requirements-cover-match.txt 四行全钉死 (Pillow 13 起、pillow-heif、opencv-python-headless、numpy), 不 -r 首图那份;
     夜跑的 lock、首图那份都不动
  §11 登记: RISKS.md R-032 (service_role 和飞书两行写了 cover-match、轮换写的 workflow 数 = 真用 service_role 的 workflow 数)、ci.yml 跑这个守卫、编译那一步编译到
     两个文件 (compileall 整个 scripts)、docs/36 有「怎么跑」那一节、workflow 文件头写了要紧的几句

反证 (每次都跑; --selftest 只跑反证): 把脚本、workflow、依赖文件改坏一百多处, 每一处都要在它那一节变红 (§1 和 §7 第一部分慢、用的是
没改过的脚本, 反证不重跑它们; 比法的尺度范围那几条反证在 docs/36 第 10.3 节记着手动跑过)。
跑法: cd scripts && python check_cover_match.py
"""
from __future__ import annotations

import contextlib
import functools
import hashlib
import importlib.util
import io
import json
import multiprocessing
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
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
    r"""*) EXC=$(awk '/^Traceback \(most recent call last\):$/ {h = ""; t = 1; next} t && h == "" && /^[^ ]/ {h = $0} END {print h}' "$CM/stderr.txt" | grep -oE '^([A-Za-z_][A-Za-z0-9_.]*(Error|Exception|Exit|Interrupt|Timeout)|cv2\.error)(:|$)' | tr -d ':' || true)""",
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


def grid(target, others, frac, seed, W=720, H=1560):
    """宫格 / 信息流: 每张封面占屏宽 frac, 目标在第一格, 旁边是别的帖。"""
    from PIL import Image
    page, _d = phone(seed, W, H)
    tw, x, y = int(W * frac), 20, 200
    for im in [target] + others:
        fr = _frame(im)
        page.paste(fr.resize((tw, int(tw * fr.size[1] / fr.size[0])), Image.LANCZOS), (x, y))
        x += tw + 12
        if x + tw > W:
            x, y = 20, y + int(tw * 4 / 3) + 40
    return page


def feed_rotated(att, seed: int, deg: float, W=720, H=1560):
    """两列信息流, 左边那张封面转了 deg 度 (App 不会这样摆: 认出来就是假对上)。"""
    from PIL import Image
    page, _d = phone(seed, W, H)
    tw = int(W * 0.46)
    fr = _frame(att)
    t = fr.resize((tw, int(tw * fr.size[1] / fr.size[0])), Image.LANCZOS).convert("RGBA")
    page.paste(t.rotate(deg, resample=Image.BICUBIC, expand=True, fillcolor=(250, 250, 250, 255)).convert("RGB"), (20, 200))
    page.paste(_frame(scene(91, 0)).resize((tw, int(tw * 4 / 3))), (W - tw - 20, 200))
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
    tall = [scene(31, v, size=(400, 1200)) for v in range(2)]   # 1:3 的长图: 详情页只露出居中的 3:4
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
        ("长图 (1:3) 的附件, 详情页露出它居中的 3:4", enc(detail(tall[0], 41)), [j(x) for x in tall], False, "first", "big"),
        ("宫格里的封面只占屏宽 24% (还在大图一档)", enc(grid(s[0], [scene(80 + k, 0) for k in range(5)], 0.24, 42)),
         [j(x) for x in s], False, "first", "big"),
        ("数据页角上的封面小图只占屏宽 11%", enc(datapage(43, s[0], 0.11)), [j(x) for x in s], False, "first", "thumb"),
        ("截图就是那个附件本身, 四边各裁 6% (显示宽约 1.14)", enc(copy_of(s[0], crop=0.06)), [j(x) for x in s], False,
         "self_copy", "big"),
        ("信息流里的封面转了 10° (兜底开着也不认)", enc(feed_rotated(s[0], 44, 10)), [j(x) for x in s], True, "no_page", None),
    ]
    flat = enc(scene(5, flat=True))
    return tuple(cases), flat, enc(Image.new("RGB", (8, 8)))[:40]


@functools.lru_cache(maxsize=None)
def matcher_outcomes() -> tuple:
    import cover_match as M
    cases, flat, broken = matcher_cases()

    def one(case):
        what, shot_b, atts_b, orb_ok, _want, _via = case
        shot = M.Shot(M.decode_gray(shot_b, M.SHOT_LONG, shot=True))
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
    return (f"合成图 {len(out)} 种都判对 (认对 / 认错 / 拉不开 / 翻转 / self_copy / 小图 / 宫格 / 长图 / EXIF / HEIC / ORB / 转了的); "
            "平涂的图 low_texture")


# ════════════════════════════════════════════════════════════════════
# §2 判一张截图、一篇帖
# ════════════════════════════════════════════════════════════════════
def R(big, thumb=0.30, orb=None, aspect=1.333, implied=0.9, t_implied=0.15):
    return {"aspect": aspect, "big": (big, implied), "thumb": (thumb, t_implied), "orb": orb}


def sec2(M, c) -> str:
    thr = {"big": 0.80, "thumb": 0.85}
    sh = lambda *atts, aspect=2.17, missing=0: {"aspect": aspect, "atts": list(atts), "missing": missing}   # noqa: E731
    cases = [
        ("第 1 个过门槛、拉开了", sh(R(0.93), R(0.40)), False, ("first", "big")),
        ("第 2 个过门槛、拉开了", sh(R(0.40), R(0.93)), False, ("other", "big")),
        ("刚好在门槛上", sh(R(0.80), R(0.69)), False, ("first", "big")),
        ("差一点没过门槛", sh(R(0.7999), R(0.30)), False, ("no_page", None)),
        ("前两名差 0.09 (拉不开)", sh(R(0.93), R(0.84)), False, ("ambiguous", "big")),
        ("前两名差 0.10 (刚好拉开)", sh(R(0.93), R(0.83)), False, ("first", "big")),
        ("前两名差 0.10 (0.90 / 0.80: 浮点数减出来是 0.0999…, 也算拉开)", sh(R(0.90), R(0.80)), False, ("first", "big")),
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
        ("拉不开, 但截图就是最高分那个附件本身: 还是 self_copy", sh(R(0.97, aspect=1.5, implied=1.0), R(0.90), aspect=1.5), False, ("self_copy", "big")),
        ("两张差不多的附件 0.99 / 0.98, 截图是第 1 张原样: self_copy, 不是 ambiguous",
         sh(R(0.99, aspect=1.5, implied=1.0), R(0.98, aspect=1.5, implied=1.0), aspect=1.5), False, ("self_copy", "big")),
        ("截图就是第 2 个附件本身", sh(R(0.40), R(0.97, aspect=1.5, implied=1.0), aspect=1.5), False, ("self_copy", "big")),
        ("最高分的不是原样, 第二名是原样的形状、差 0.12: 看最高分那个, first",
         sh(R(0.97, aspect=1.5, implied=0.9), R(0.85, aspect=1.5, implied=1.0), aspect=1.5), False, ("first", "big")),
        ("附件宽高比 1.85 (不到手机屏 1.9), 截图 1.92 (差 5% 以内): self_copy, 手机屏看的是附件",
         sh(R(0.97, aspect=1.85, implied=1.0), aspect=1.92), False, ("self_copy", "big")),
        ("同分 0.97: 第 1 个是裁成 1:1 的、第 2 个是原样的形状: 取次序靠前的第 1 个, 不是原样 → ambiguous",
         sh(R(0.97, aspect=1.0, implied=1.0), R(0.97, aspect=1.5, implied=1.0), aspect=1.5), False, ("ambiguous", "big")),
        ("同分 0.97: 第 1 个是原样的形状、第 2 个是裁成 1:1 的: 取第 1 个 → self_copy",
         sh(R(0.97, aspect=1.5, implied=1.0), R(0.97, aspect=1.0, implied=1.0), aspect=1.5), False, ("self_copy", "big")),
        ("兜底认出来的是原样的那张 (显示宽 1.0、宽高比对上): ORB 一档也记 self_copy",
         sh(R(0.5, orb=(0.92, "big", 1.0), aspect=1.5), R(0.5), aspect=1.5), True, ("self_copy", "orb")),
        ("附件纹理太少 (None) 不比", sh(None, R(0.93)), False, ("other", "big")),
        ("第 2 个附件拿不到: 第 1 个再高也说不上", sh(R(0.93), None, missing=1), False, ("ambiguous_missing", "big")),
        ("第 3 个附件比的时候出错: 一样说不上", sh(R(0.30), R(0.93), None, missing=1), False, ("ambiguous_missing", "big")),
        ("缺了一个附件、前两名也拉不开: ambiguous_missing", sh(R(0.93), R(0.88), None, missing=1), False, ("ambiguous_missing", "big")),
        ("缺了一个附件、大图没过、小图过了: 小图一档也说不上",
         sh(R(0.50, thumb=0.95), R(0.40, thumb=0.30), None, missing=1), False, ("ambiguous_missing", "thumb")),
        ("缺了一个附件、只有 ORB 认出来: ORB 一档也说不上",
         sh(R(0.5, orb=(0.92, "big", 0.9)), R(0.5), None, missing=1), True, ("ambiguous_missing", "orb")),
        ("缺了一个附件、谁都没过门槛: no_page_missing (拿不到的那张可能正是截图里的)", sh(R(0.50), None, missing=1), False,
         ("no_page_missing", None)),
        ("缺了一个附件、大图小图都没过、兜底认出来但不能用: no_page_missing",
         sh(R(0.5, orb=(0.92, "big", 0.9)), R(0.5), None, missing=1), False, ("no_page_missing", None)),
        ("缺了一个附件、截图就是最高分那张本身: self_copy", sh(R(0.97, aspect=1.5, implied=1.0), None, aspect=1.5, missing=1), False, ("self_copy", "big")),
        ("两张差不多的附件 0.99 / 0.98 又缺了一个, 截图是第 1 张原样: 还是 self_copy",
         sh(R(0.99, aspect=1.5, implied=1.0), R(0.98, aspect=1.5, implied=1.0), None, aspect=1.5, missing=1), False, ("self_copy", "big")),
        ("缺了一个附件、截图就是第 2 个附件本身: self_copy (不只认第 1 个)",
         sh(R(0.40), R(0.97, aspect=1.5, implied=1.0), None, aspect=1.5, missing=1), False, ("self_copy", "big")),
        ("缺了一个附件、截图就是手机屏比例的那张: self_copy_phone",
         sh(R(0.97, aspect=2.17, implied=1.0), None, aspect=2.17, missing=1), False, ("self_copy_phone", "big")),
        ("缺了一个附件、兜底认出来的是原样的那张: ORB 一档也是 self_copy",
         sh(R(0.5, orb=(0.92, "big", 1.0), aspect=1.5), R(0.5), None, aspect=1.5, missing=1), True, ("self_copy", "orb")),
        ("缺了一个附件、宽高比对上但显示宽只有 0.9: 不是原样, ambiguous_missing (缺了附件不当显示宽是 1.0)",
         sh(R(0.97, aspect=1.5, implied=0.9), None, aspect=1.5, missing=1), False, ("ambiguous_missing", "big")),
        ("缺了一个附件、同分 0.97: 第 1 个是裁成 1:1 的、第 2 个是原样的形状: 照样取第 1 个, 不是原样 → ambiguous_missing",
         sh(R(0.97, aspect=1.0, implied=1.0), R(0.97, aspect=1.5, implied=1.0), None, aspect=1.5, missing=1), False,
         ("ambiguous_missing", "big")),
        ("缺了一个附件、同分 0.97: 第 1 个是原样的形状、第 2 个是裁成 1:1 的: 照样取第 1 个 → self_copy",
         sh(R(0.97, aspect=1.5, implied=1.0), R(0.97, aspect=1.0, implied=1.0), None, aspect=1.5, missing=1), False, ("self_copy", "big")),
        ("小图一档同分 0.97: 第 1 个是裁成 1:1 的、第 2 个是原样的形状: 小图一档也取第 1 个 → ambiguous",
         sh(R(0.50, thumb=0.97, aspect=1.0, t_implied=1.0), R(0.50, thumb=0.97, aspect=1.5, t_implied=1.0), aspect=1.5), False,
         ("ambiguous", "thumb")),
        ("兜底一档同分 0.97: 第 1 个是裁成 1:1 的、第 2 个是原样的形状: 兜底一档也取第 1 个 → ambiguous",
         sh(R(0.5, orb=(0.97, "big", 1.0), aspect=1.0), R(0.5, orb=(0.97, "big", 1.0), aspect=1.5), aspect=1.5), True,
         ("ambiguous", "orb")),
        ("缺了一个附件、截图就是第 2 个附件本身、那张是手机屏比例: self_copy_phone (不只认第 1 个)",
         sh(R(0.40), R(0.97, aspect=2.17, implied=1.0), None, aspect=2.17, missing=1), False, ("self_copy_phone", "big")),
    ]
    for what, s, orb_ok, want in cases:
        got = M.classify_shot(s, thr, orb_ok)
        assert got == want, f"{what}: 要 {want}, 实际 {got}"
    agg = [(["first", "no_page"], "first"), (["other"], "other"), (["first", "other"], "ambiguous"),
           (["ambiguous", "no_page"], "ambiguous"), (["first", "ambiguous"], "first"), (["self_copy", "no_page"], "self_copy"),
           (["self_copy", "first"], "first"), (["self_copy_phone"], "self_copy"), (["no_page", "no_page"], "no_page"), ([], "no_page"),
           (["ambiguous", "self_copy"], "ambiguous"), (["self_copy", "ambiguous"], "ambiguous"),
           (["ambiguous_missing", "no_page"], "ambiguous"), (["first", "ambiguous_missing"], "first"),
           (["self_copy", "ambiguous_missing"], "ambiguous"), (["ambiguous_missing"], "ambiguous"),
           (["no_page_missing"], "no_page"), (["no_page_missing", "no_page"], "no_page"), (["no_page_missing", "first"], "first"),
           (["self_copy", "no_page_missing"], "self_copy"), (["no_page_missing", "ambiguous_missing"], "ambiguous")]
    for rs, want in agg:
        assert M.aggregate_post(rs) == want, f"一篇帖 {rs}: 要 {want}, 实际 {M.aggregate_post(rs)}"
    i37 = [(["no_page", "other"], "exposed"), (["ambiguous"], "exposed"), (["self_copy", "self_copy_phone"], "self_copy"),
           (["self_copy_phone"], "self_copy_phone"), (["no_page"], "no_page"), (["ambiguous_missing"], "missing_att"),
           (["no_page", "ambiguous_missing"], "missing_att"), (["self_copy", "ambiguous_missing"], "missing_att"),
           (["self_copy_phone", "ambiguous_missing"], "missing_att"), (["ambiguous_missing", "ambiguous_missing"], "missing_att"),
           (["ambiguous_missing", "other"], "exposed"), (["ambiguous_missing", "ambiguous"], "exposed"),
           (["no_page_missing"], "missing_att"), (["no_page", "no_page_missing"], "missing_att"),
           (["self_copy", "no_page_missing"], "missing_att"), (["self_copy_phone", "no_page_missing"], "missing_att"),
           (["no_page_missing", "first"], "exposed")]
    for rs, want in i37:
        assert M.aggregate_i37(rs) == want, f"I-37 {rs}: 要 {want}, 实际 {M.aggregate_i37(rs)}"
    dup = sh(R(0.99, aspect=1.5, implied=1.0), R(0.98, aspect=1.5, implied=1.0), aspect=1.5)
    got37 = M.aggregate_i37([M.classify_shot(dup, thr, False)[0]] * 30)
    assert got37 == "self_copy", f"30 篇笔记截图都是两张差不多的附件之一的原样: 不能算「露出来」, 实际 {got37}"
    # 笔记截图原样放的是拿不到的那张 B, 另一张 A (B 裁成 1:1 的) 过了门槛: 不是 self_copy 的形状, 也不能算「露出来」
    crop = sh(R(0.90, aspect=1.0, implied=1.0), None, aspect=1.333, missing=1)
    got37 = M.aggregate_i37([M.classify_shot(crop, thr, False)[0]])
    assert got37 == "missing_att", f"缺了附件、过门槛的那张不是原样: I-37 记 missing_att (不算露出来), 实际 {got37}"
    # 能比的那张谁都没过门槛、另一张拿不到: 拿不到的那张可能正是发布页里露出来的那张, I-37 也说不上 (不能当「没露出来」进分母)
    got37 = M.aggregate_i37([M.classify_shot(sh(R(0.40), None, missing=1), thr, False)[0]])
    assert got37 == "missing_att", f"缺了附件、谁都没过门槛: I-37 记 missing_att (不当 no_page 进分母), 实际 {got37}"
    m = M.shot_margin(sh(R(0.70, thumb=0.95)), thr)
    assert m is not None and abs(m - 0.10) < 1e-9, f"离门槛多远取两档里最好的那一档: {m}"
    m = M.shot_margin(sh(R(0.85)), {"big": 0.80, "thumb": None})
    assert m == 0.05, f"0.85 离门槛 0.80 正好 0.05 (取到 4 位小数, 不是 0.0499…, 不落进「挨着门槛」): {m!r}"
    assert M.shot_margin(sh(R(0.97, aspect=1.5, implied=1.0), aspect=1.5), thr) is None, "self_copy 那样的截图不进「拉开」那条"
    return (f"{len(cases)} 张截图、{len(agg)} 种合法、{len(i37)} 种 I-37 都对; 先大图、再小图、再 ORB; self_copy 要过门槛、宽高比对上 "
            "(看最高分那个附件、同分取靠前的, 三档都先于拉开、缺附件判); 缺了附件的三档都记 ambiguous_missing、谁都没过记 "
            "no_page_missing (I-36 当 ambiguous / no_page, I-37 都记 missing_att)")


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
    # 反例过没过门槛, 兜底那一半 (判定里兜底认出来的算对上, 反例这边要一样数)
    ob = lambda s, tier: {"big": 0.30, "thumb": 0.30, "orb": (s, tier, 1.0)}     # noqa: E731 — 主做法两档都很低, 只有兜底高
    assert M.neg_over(ob(0.85, "big"), thr, True), "兜底开着: 反例兜底的分数过了大图一档的门槛 (0.85) 也算过门槛"
    assert not M.neg_over(ob(0.85, "big"), thr) and not M.neg_over(ob(0.99, "big"), thr, False), "兜底关着 (默认): 兜底的分数不看"
    assert not M.neg_over(ob(0.849, "big"), thr, True), "兜底开着、兜底差一点没过 (0.849 < 0.85): 不算"
    assert M.neg_over(ob(0.90, "thumb"), thr, True) and not M.neg_over(ob(0.89, "thumb"), thr, True), \
        "兜底落在小图一档: 按小图一档的门槛 0.90 (0.89 不过)"
    assert not M.neg_over(ob(0.99, "thumb"), {"big": 0.85, "thumb": None}, True), "兜底落在判不了的那一档 (门槛 None): 不算"
    assert not M.neg_over({"big": 0.30, "thumb": 0.30, "orb": None}, thr, True) and not M.neg_over({"big": 0.30, "thumb": 0.30}, thr, True), \
        "兜底开着、反例没有兜底的分数: 不算"
    assert M.neg_over({"big": 0.90, "thumb": 0.30, "orb": None}, thr, True), "兜底开着, 主做法过了照样算"
    # Run.neg_pairs 出的兜底分数是每一档一条 (B 帖几个附件里那一档最高的); 每一条按它自己那一档的门槛 (TV#323 复审)
    two = lambda b, t: {"big": 0.30, "thumb": 0.30, "orb": [(b, "big", 0.9), (t, "thumb", 0.15)]}   # noqa: E731
    assert M.neg_over(two(0.84, 0.90), thr, True) and M.neg_over(two(0.85, 0.30), thr, True) and \
        not M.neg_over(two(0.84, 0.89), thr, True) and not M.neg_over(two(0.99, 0.99), thr), \
        "兜底两档各一条: 大图那条没过 0.85、小图那条过了 0.90 也算; 两条都没过不算; 兜底关着不看"
    assert not M.orb_usable([two(0.84, 0.90)], thr) and M.orb_usable([two(0.84, 0.89), {"orb": []}], thr) and \
        not M.orb_usable([two(0.30, 0.99)], {"big": 0.85, "thumb": 0.90}), "兜底能不能用: 每一档按自己的门槛 (小图那条过了就不能用)"
    assert M.neg_orbs({"orb": (0.9, "big", 1.0)}) == [(0.9, "big", 1.0)] and M.neg_orbs({"orb": None}) == M.neg_orbs({}) == [], \
        "老的写法 (单独一条、None、没有这个键) 也认"
    got = M.orb_per_tier([(0.80, "thumb", 0.15), (0.90, "big", 0.9), (0.88, "thumb", 0.2), (0.70, "big", 0.9)])
    assert got == [(0.90, "big", 0.9), (0.88, "thumb", 0.2)], f"B 帖几个附件的兜底分数: 每一档留那一档最高的 (不是先碰上的): {got}"
    # 校准里每个项目自己那一组按这一类的兜底开关数: 那一组是 clean 的一部分, 兜底能用 (orb_usable) 就是 clean 里兜底一对都没过,
    # 所以开不开兜底数出来一样 (随机反例核; 兜底不能用的那些也数一下, 免得核了个空)
    rnd = random.Random(187)
    usable = differ = 0
    for _ in range(400):
        tr = {"big": rnd.choice([None, 0.80, 0.85]), "thumb": rnd.choice([None, 0.85, 0.90])}
        o1 = lambda tier: (round(rnd.uniform(0.5, 1.0), 4), tier, 1.0)     # noqa: E731
        negs = [{"big": rnd.uniform(0.2, 0.9), "thumb": rnd.uniform(0.2, 0.9),
                 "orb": rnd.choice([None, o1(rnd.choice(["big", "thumb"])), [o1("big"), o1("thumb")], [o1("thumb")]])}
                for _ in range(rnd.randint(1, 6))]
        if M.orb_usable(negs, tr):
            usable += 1
            assert all(M.neg_over(n, tr, True) == M.neg_over(n, tr) for n in negs), \
                f"兜底能用 (反例里兜底一对都没过), 开不开兜底数出来却不一样: {tr} {negs}"
        else:
            differ += any(M.neg_over(n, tr, True) != M.neg_over(n, tr) for n in negs)
    assert usable >= 100 and differ >= 50, f"随机反例要两种都有: 兜底能用 {usable} 组、不能用且开了兜底数得不一样 {differ} 组"
    return (f"门槛 {len(cases)} 种 (第二高 / 最高 / 下限 / 封顶 / 没有反例); 项目自己那一组; 挨着门槛; 35 篇才砍; 兜底能不能用; "
            f"反例过门槛按兜底开关数 (兜底能用时开不开一样: 随机 {usable} 组)")


# ════════════════════════════════════════════════════════════════════
# §4 判定的关
# ════════════════════════════════════════════════════════════════════
def sec4(M, c) -> str:
    V = M.i36_verdict
    for first, decided, want in ((20, 20, "confirmed"), (24, 25, "confirmed"), (29, 30, "confirmed"), (55, 60, "confirmed"),
                                 (19, 20, "cannot_judge"), (27, 30, "cannot_judge"), (45, 50, "cannot_judge"),
                                 (19, 19, "cannot_judge"), (0, 25, "not_cover"), (5, 25, "not_cover"), (8, 25, "cannot_judge"),
                                 (7, 25, "not_cover")):       # 7/25 的上界 0.476: 在 0.45 和 0.50 之间
        got = V(first, decided - first, None)
        assert got[0] == want, f"I-36 {first}/{decided}: 要 {want}, 实际 {got}"
    assert V(19, 0, None)[1] == "too_few_decided" and V(27, 3, None)[1] == "in_between"
    assert V(0, 10, None)[:2] == ("cannot_judge", "too_few_decided"), "判出来不到 20 篇: 上界再低也不说「不是封面」"
    assert V(30, 0, "cover_not_in_attachments")[:2] == ("cannot_judge", "cover_not_in_attachments"), "两道关没过就判不了"
    # a: 多图帖对上比例
    ok, up, lo = M.gate_a(10, 40, 50, 60)
    assert not ok and up < 0.7 * lo, f"多图帖 10/40 对上、单图帖 50/60: 判不了 ({up:.3f} < 0.7 × {lo:.3f})"
    assert M.gate_a(20, 40, 50, 60)[0], "多图帖 20/40、单图帖 50/60: 过"
    assert M.gate_a(5, 30, 0, 12)[0], "单图帖一篇没中: 0.7 × 0 拦不住任何项目"
    ok, up, lo = M.gate_a(12, 25, 20, 20)
    assert ok and abs(lo - 0.839) < 0.001, f"单图帖 20/20 用 Wilson 下界 0.839 (不是 1.0): 多图帖上界 {up:.3f} ≥ 0.7 × {lo:.3f}, 过"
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
                                        (3, 0, 40, ("not_own", None)), (60, 30, 100, ("own_image", None)),
                                        (3, 0, 30, ("cannot_judge", "in_between"))):   # 3/30 的上界 0.256: 在 0.20 和 0.30 之间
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
                              {("D", "XIWU_phase2"): (30, 42), ("R", "TUGE_phase1"): (0, 12), ("R", "SPX_phase1"): (40, 60)},
                              ["XIWU_phase2", "TUGE_phase1", "SPX_phase1", "OKMAN_phase1"], 60)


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
    assert got["projects"] == ["OKMAN_phase1", "SPX_phase1", "TUGE_phase1", "XIWU_phase2"] and got["cap"] == 60, \
        f"校准了哪些项目、每类每项目最多几篇也在这一行里: {got['projects']} {got['cap']}"
    t95 = M.parse_calib_line(_resign(M, body.replace("D.big:0.840", "D.big:0.950")))
    assert t95[1] is None and t95[0]["thr"][("D", "big")] == 0.95, "门槛正好 0.950 (校准出得来) 要读得回"
    t80 = M.parse_calib_line(_resign(M, body.replace("D.big:0.840", "D.big:0.800")))
    assert t80[1] is None and t80[0]["thr"][("D", "big")] == 0.8, "门槛正好 0.800 要读得回"
    assert M.parse_calib_line(_resign(M, body.replace("cap=60", "cap=20")))[0]["cap"] == 20, "max_posts 调低过的校准也认"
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
        ("砍掉的项目不在校准过的名单里 (校验码重算过)", _resign(M, body.replace("prj=OKMAN_phase1,SPX_phase1,TUGE_phase1,",
                                                                      "prj=OKMAN_phase1,SPX_phase1,")), "inconsistent"),
        ("有命中数的项目不在名单里 (校验码重算过)", _resign(M, body.replace(",XIWU_phase2;cap", ";cap")), "inconsistent"),
        ("名单里一个项目写了两遍 (校验码重算过)", _resign(M, body.replace("prj=OKMAN_phase1,", "prj=OKMAN_phase1,OKMAN_phase1,")),
         "format"),
        ("每类最多 0 篇 (校验码重算过)", _resign(M, body.replace("cap=60", "cap=0")), "format"),
        ("每类最多 61 篇, 比写死的上限还多 (校验码重算过)", _resign(M, body.replace("cap=60", "cap=61")), "format"),
        ("没有校准名单那一截 (旧格式, 校验码重算过)", _resign(M, body[:body.index(";prj=")]), "format"),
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
        self.fail, self.boom = set(), set()      # 下载失败的附件; 比的时候出错的 (截图, 附件)
        self.low = set()                         # 纹理太少的附件 (比的时候回 None、不算出错)

    def tok(self, kind: str) -> str:
        self.n += 1
        return f"{CANARY}{kind}{self.n:05d}tok"

    def post(self, pid: str, n_atts: int, shots: int = 1, *, col="笔记配图", shotcol="相关截图", platform="xiaohongshu",
             account=None, link=None, rel: int = 0) -> dict:
        """account=None 给一个独有的账号, "" 是空的; link 给了就是这个发布链接 (同一篇记了几行); rel: 再加几个「相关截图」。"""
        nid = f"{CANARY}-note-{self.n:05d}-{pid}"
        atts = [self.tok("A") for _ in range(n_atts)]
        sh = [self.tok("S") for _ in range(shots)]
        rs = [self.tok("R") for _ in range(rel)]
        f = lambda t, nm: {"file_token": t, "name": f"{CANARY}_{nm}_{t}.jpg", "type": "image/jpeg", "size": 1234,   # noqa: E731
                           "url": f"https://open.feishu.cn/open-apis/drive/v1/medias/{t}/download?extra={CANARY}EXTRA"}
        cols = {col: [f(t, "img") for t in atts], shotcol: [f(t, "shot") for t in sh]}
        if rs:
            cols["相关截图"] = [f(t, "rel") for t in rs]
        self.notes.append({"note_id": nid, "project_id": pid, "account_id": f"{CANARY}acct{self.n}" if account is None else account,
                           "platform": platform, "publish_url": link or f"https://www.xiaohongshu.com/explore/{CANARY}{self.n}",
                           "content_sha": f"{CANARY}sha{self.n}", "cols": cols})
        self.sources.append({"note_id": nid, "project_id": pid, "source_column": col, "n_files": n_atts})
        return {"nid": nid, "atts": atts, "shots": sh, "rel": rs, "rank": self.M._rank(nid)}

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

    def video(self, tok: str) -> None:
        """这个附件改成视频 (下载那一步就不下, 算拿不到)。"""
        for n in self.notes:
            for col in n["cols"].values():
                for f in col:
                    if f["file_token"] == tok:
                        f["type"], f["name"] = "video/mp4", f["name"][:-4] + ".mp4"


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
    for i in range(65):                                      # 单图帖 65 篇: 校准每类每项目只比 60 篇
        p = w.post("SYNM_phase1", 1, 1)
        w.set(p["shots"][0], p["atts"][0], big=0.95)
    rio = []
    for i in range(35):                                      # RIO: 只给反例 (单图帖不进「应该对上」), 判定那一趟做 I-37
        p = w.post("RIO_phase1", 1, 1, col="内容配图", shotcol="笔记截图")
        rio.append(p)
    for i in range(70):                                      # 再 70 篇 + 同一篇记了两行: 106 篇, I-37 只比 100 篇
        p = w.post("RIO_phase1", 1, 1, col="内容配图", shotcol="笔记截图")
        w.set(p["shots"][0], p["atts"][0], big=0.93)
    for i in range(2):
        p = w.post("RIO_phase1", 1, 1, col="内容配图", shotcol="笔记截图", link=f"https://www.xiaohongshu.com/explore/{CANARY}riodup")
        w.set(p["shots"][0], p["atts"][0], big=0.93)
    for i in range(10):
        w.post("TXQ_phase1", 1, 1, col="内容配图", shotcol="笔记截图")
    roles["txq_dup"] = [w.post("TXQ_phase1", 1, 1, col="内容配图", shotcol="笔记截图",
                               link=f"https://www.xiaohongshu.com/explore/{CANARY}txqdup") for _ in range(2)]   # 同一篇: 只比一次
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
    # 平台是抖音、但不是 LNKT 的帖: 一样跳过、不下载
    roles["douyin_other"] = w.post("SYNA_phase1", 2, 1, platform="douyin")
    # SYNK: 同一篇记了几行 (同发布链接只取一篇)、附件和截图超过 6 个 (只取前 6 个)、专门截图列和「相关截图」都有 (只取专门的)
    dup = f"https://www.xiaohongshu.com/explore/{CANARY}dup"
    roles["synk_dup_multi"] = [w.post("SYNK_phase1", 2, 1, link=dup + "m") for _ in range(3)]
    roles["synk_dup_single"] = [w.post("SYNK_phase1", 1, 1, link=dup + "s") for _ in range(2)]
    roles["synk_wide"] = w.post("SYNK_phase1", 8, 8)
    w.set(roles["synk_wide"]["shots"][0], roles["synk_wide"]["atts"][0], big=0.95)   # 第 1 个 0.95: 第 7、8 个没比, 算缺了, 只能是 ambiguous
    roles["synk_ded"] = w.post("SYNK_phase1", 2, 8, shotcol="发布截图", rel=2)
    # I-37: 30 篇发布页里露出来, 5 篇笔记截图就是图本身
    for i, p in enumerate(sorted(rio, key=lambda p: p["rank"])):
        if i < 30:
            w.set(p["shots"][0], p["atts"][0], big=0.93)
        else:
            w.set(p["shots"][0], p["atts"][0], big=0.97, implied=1.0)
            w.aspect[p["shots"][0]] = 1.333
            roles.setdefault("rio_self_copy", set()).add(p["shots"][0])
    # 缺了附件 (放在最后造, 前面那些帖的编号、抽的次序都不变): SYNJ 65 篇多图帖, 第 1 个附件 0.95, 第 2 个下载失败 / 是视频 /
    # 比的时候出错 → 都是 ambiguous, 一篇都不算判出来, 也不让「判出来满 60」早停
    for i, p in enumerate(multi("SYNJ_phase1", 65)):
        w.set(p["shots"][0], p["atts"][0], big=0.95)
        if i % 5 == 0:
            w.boom.add((p["shots"][0], p["atts"][1]))
        elif i % 5 == 1:
            w.video(p["atts"][1])
        else:
            w.fail.add(p["atts"][1])
    # TXQ 一篇两张内容配图的帖, 第 2 张下载失败, 笔记截图对第 1 张 0.95: I-37 记 missing_att、不进分母; I-36 那边是 ambiguous;
    # 它的一张相关截图对第 1 张也是 0.95: 旁证同样记 missing_att
    p = w.post("TXQ_phase1", 2, 1, col="内容配图", shotcol="笔记截图", rel=1)
    w.set(p["shots"][0], p["atts"][0], big=0.95)
    w.set(p["rel"][0], p["atts"][0], big=0.95)
    w.fail.add(p["atts"][1])
    # TXQ 再一篇两张图的, 第 2 张下载失败, 笔记截图对第 1 张只有 0.30 (谁都没过): no_page_missing → I-37 也记 missing_att、
    # 不当「没露出来」进分母 (拿不到的那张可能正是露出来的那张); I-36 那边照旧 no_page
    p = w.post("TXQ_phase1", 2, 1, col="内容配图", shotcol="笔记截图")
    w.fail.add(p["atts"][1])
    # SYNE 再一篇单图帖, 唯一那一对比的时候出错: 校准那一趟当没比 (和纹理太少一样记 low_texture), 不进 compared、不进命中数;
    # 算进去的话 SYNE 就是 35 篇一篇没中, 会被 no_hit_calib 砍掉
    p = w.post("SYNE_phase1", 1, 1)
    w.boom.add((p["shots"][0], p["atts"][0]))
    # SYNH 再一篇单图帖, 两张截图: 第 1 张对上 0.95, 第 2 张那一对比的时候出错 → 不是「每一对都出错」, 照样算比过、算命中
    p = w.post("SYNH_phase1", 1, 2)
    w.set(p["shots"][0], p["atts"][0], big=0.95)
    w.boom.add((p["shots"][1], p["atts"][0]))
    # TXQ 一篇 8 张内容配图的帖, 笔记截图、相关截图对第 1 张都是 0.95: 第 7、8 张不下载、算缺了 → I-37 记 missing_att
    # (旁证也是), 不进分母; I-36 那边是 ambiguous
    roles["txq_wide"] = p = w.post("TXQ_phase1", 8, 1, col="内容配图", shotcol="笔记截图", rel=1)
    w.set(p["shots"][0], p["atts"][0], big=0.95)
    w.set(p["rel"][0], p["atts"][0], big=0.95)
    # 附件全是纹理太少的 (比的时候都回 None、没出错): SYNG 一篇两张图的 (I-36)、TXQ 一篇两张内容配图的 (I-37, I-36 那边也是)
    # → 记 low_texture, 不进 compared
    p = w.post("SYNG_phase1", 2, 1)
    w.low.update(p["atts"])
    p = w.post("TXQ_phase1", 2, 1, col="内容配图", shotcol="笔记截图")
    w.low.update(p["atts"])
    roles.update({"lnkt": lnkt, "synb_multi": syb, "syne_multi": syne, "rio": rio})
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


class GoneError(Exception):
    def __init__(self):
        super().__init__(f"404 {CANARY}")
        self.status = "not_found"


def fake_run(M, w: World, argv: list, *, store=None, check="ok", refuse=False) -> tuple[int, str, dict, list, FakeStore]:
    """check: "ok" / "failed" 换成假的自检; None 用真的自检 (真的会去下载)。"""
    calls: list = []
    st = store or FakeStore(w)

    def download(f):
        calls.append(f["file_token"])
        if refuse:
            raise RefusedError()
        if f["file_token"] in w.fail:
            raise GoneError()
        return b"x" + f["file_token"].encode()

    def prep_att(b, f):
        t = f["file_token"]
        return SimpleNamespace(token=t, low=t in w.low, aspect=1.333,
                               dhash=w.dhash.get(t, int(hashlib.sha256(t.encode()).hexdigest(), 16)))

    def prep_shot(b, f):
        t = f["file_token"]
        return SimpleNamespace(token=t, aspect=w.aspect.get(t, 2.17))

    def pair(shot, att):
        if att is None or att.low:
            return None
        if (shot.token, att.token) in w.boom:
            raise RuntimeError(TEXT_CANARY)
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


def _tokens(w: World, pid: str) -> set:
    return {f["file_token"] for n in w.notes if n["project_id"] == pid for col in n["cols"].values() for f in col}


def sec6(M, c) -> str:
    w, roles = build_world(M)
    lnkt_tokens = {t for p in roles["lnkt"] for t in p["atts"] + p["shots"]}
    dy = roles["douyin_other"]
    lnkt_tokens |= set(dy["atts"] + dy["shots"])
    rio_tokens = _tokens(w, "RIO_phase1")
    # ── 校准 ──
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate"])
    _no_leak("校准", text)
    assert rc == 0 and rep["status"] == "ok" and rep["tool"] == "cover-match" and rep["step"] == "calibrate", f"校准: {rc} {rep.get('status')}"
    assert not lnkt_tokens & set(calls), "LNKT / 别的抖音帖的文件被下载了"
    assert rep["skipped_douyin"] == {"LNKT_phase1": 4, "SYNA_phase1": 1}, f"LNKT 跳过 4 篇、SYNA 里那篇抖音的也跳过: {rep['skipped_douyin']}"
    r = rep["classes"]["R"]
    assert r["thresholds"] == {"big": 0.8, "thumb": 0.8}, f"R 类的门槛: {r['thresholds']} (同账号的 0.97 不能顶门槛)"
    assert r["same_account"] == {"pairs": 2, "over": 2}, f"同账号的对子单独数: {r['same_account']}"
    assert r["negatives"]["big"]["max"] == 0.3, f"同账号的对子不进反例那一组: {r['negatives']['big']}"
    e = rep["projects"]["SYNE_phase1"]["R"]
    assert (e["posts"], e["compared"], e["hits"], e["status"].get("low_texture"), e["cut"]) == (35, 34, 0, 1, None) and \
        rep["downloads"].get("pair_error") == 2, \
        f"SYNE 那篇单图帖唯一那一对比的时候出错: 当没比 (low_texture), compared 34、hits 0 不变, 不因为它凑满 35 篇被 " \
        f"no_hit_calib 砍掉: {e} {rep['downloads']}"
    line = rep["calib_line"]
    got, why, _d = M.parse_calib_line(line)
    assert why is None, f"校准出的那一行自己读不回: {why}"
    assert got["cut"] == {("SYNB_phase1", "R"): "no_hit_calib"}, f"36 篇没中的砍、34 篇的不砍: {got['cut']}"
    assert got["hits"] == {("R", "SYNA_phase1"): (10, 10), ("R", "SYNB_phase1"): (0, 36), ("R", "SYNE_phase1"): (0, 34),
                           ("R", "SYNH_phase1"): (31, 31), ("R", "SYNS_phase1"): (3, 3), ("D", "SYND_phase1"): (6, 6),
                           ("R", "SYNK_phase1"): (0, 1), ("R", "SYNM_phase1"): (60, 60)}, \
        f"单图帖命中数 (RIO / TXQ 不进; 同链接的两篇只比一篇; 每类每项目最多 60 篇): {got['hits']}"
    assert got["cap"] == 60 and set(got["projects"]) == {n["project_id"] for n in w.notes} - {"LNKT_phase1"}, \
        f"那一行记着校准了哪些项目 (LNKT 不算)、每类最多 60 篇: {got['projects']} {got['cap']}"
    assert sum(t in calls for p in roles["synk_dup_single"] for t in p["atts"]) == 1, "同一个发布链接的两篇单图帖只下载一篇"
    assert rep["projects"]["RIO_phase1"]["D"]["neg_pairs"] > 0 and rep["projects"]["RIO_phase1"]["D"]["compared"] == 0
    assert rep["projects"]["RIO_phase1"]["D"]["posts"] == 60, "RIO 的单图帖 (只给反例) 也是每类最多 60 篇"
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
    assert rep["calib"]["line"] == line and rep["calib"]["cut"] == {"SYNB_phase1.R": "no_hit_calib"} and rep["calib"]["cap"] == 60
    assert not lnkt_tokens & set(calls), "判定那一趟下载了 LNKT / 别的抖音帖的文件"
    assert not {t for p in roles["synb_multi"] for t in p["atts"] + p["shots"]} & set(calls), "校准砍掉的项目第二天不该下载"
    i36 = rep["i36"]
    want = {"SYNA_phase1": ("confirmed", None, "decided_60"), "SYNB_phase1": ("cannot_judge", "no_hit_calib", None),
            "SYNC_phase1": ("cannot_judge", "too_few_decided", "cap"), "SYND_phase1": ("confirmed", None, "exhausted"),
            "SYNE_phase1": ("cannot_judge", "no_hit_30", "no_hit_30"), "SYNF_phase1": ("cannot_judge", "in_between", "exhausted"),
            "SYNG_phase1": ("not_cover", None, "exhausted"), "SYNH_phase1": ("cannot_judge", "cover_not_in_attachments", "exhausted"),
            "SYNI_phase1": ("cannot_judge", "too_few_decided", "exhausted"),
            "SYNK_phase1": ("cannot_judge", "too_few_decided", "exhausted"),
            "SYNJ_phase1": ("cannot_judge", "too_few_decided", "exhausted"),
            "TXQ_phase1": ("cannot_judge", "too_few_decided", "exhausted")}
    assert set(i36) == set(want), f"判了哪些项目: {sorted(i36)}"
    for pid, (v, why, stopped) in want.items():
        e = i36[pid]
        assert (e["verdict"], e["reason"], e.get("stopped")) == (v, why, stopped), \
            f"{pid}: 要 {(v, why, stopped)}, 实际 {(e['verdict'], e['reason'], e.get('stopped'))}"
    # 附件全是纹理太少的 (比的时候都回 None、没出错): 记 low_texture, 不进 compared
    e = i36["SYNG_phase1"]
    assert e["status"] == {"ok": 26, "low_texture": 1} and e["classes"] == {"R": {"other": 25, "compared": 25}} and \
        i36["TXQ_phase1"]["status"] == {"ok": 4, "low_texture": 1}, \
        f"I-36: SYNG、TXQ 各一篇两张图都纹理太少: low_texture, 不进 compared (SYNG 照旧 25 篇): {e['status']} {e['classes']} " \
        f"{i36['TXQ_phase1']['status']}"
    e = rep["i37"]["TXQ_phase1"]
    assert e["status"] == {"ok": 15, "low_texture": 1}, f"I-37: TXQ 那篇两张内容配图都纹理太少: low_texture, 不进 counts: {e}"
    assert i36["SYNA_phase1"]["decided"] == 60 and i36["SYNC_phase1"]["classes"]["R"]["compared"] == 150
    e = i36["SYNJ_phase1"]
    assert e["classes"] == {"R": {"ambiguous": 65, "compared": 65}} and e["decided"] == 0 and e["stopped"] == "exhausted", \
        f"SYNJ: 第 2 个附件下载失败 / 是视频 / 比的时候出错, 第 1 个再高也只算 ambiguous、不算判出来、不让早停: {e}"
    assert e["status"].get("ok") == 65 and (rep["downloads"].get("not_found"), rep["downloads"].get("video"),
                                            rep["downloads"].get("pair_error")) == (39 + 4, 13, 13), \
        f"SYNJ 三种缺法都走到了 (下载失败另有 TXQ 那两张, I-36、I-37 各下一次): {e['status']} {rep['downloads']}"
    assert i36["SYNE_phase1"]["classes"]["R"]["compared"] == 30
    assert sum(1 for p in roles["syne_multi"] if p["atts"][0] in set(calls)) == 30, "SYNE 只下载了头 30 篇多图帖"
    assert i36["SYND_phase1"]["first_lower"] == 0.805 and i36["SYNH_phase1"]["gate_a"]["R"]["single_from"] == "project"
    assert i36["SYNA_phase1"]["gate_a"]["R"]["single_from"] == "pooled", "单图帖不到 20 篇用同一类合起来的"
    th = rep["thresholds"]["D"]["big"]
    assert th["copied"] == 0.8 and th["final"] == 0.9 and th["sibling"]["raised"], f"同篇第二名过门槛的超过 2%, 门槛提到 0.90: {th}"
    assert rep["thresholds"]["R"]["big"]["final"] == 0.8
    assert rep["neg_drift"]["R"]["bad"] is False and rep["neg_drift"]["R"]["pairs"] > 0
    # 同一篇记了几行只比一篇; 附件、截图只取前 6 个; 专门截图列和相关截图都有的只比专门的
    assert sum(p["atts"][0] in calls for p in roles["synk_dup_multi"]) == 1, "同一个发布链接的三篇多图帖只下载一篇"
    k = i36["SYNK_phase1"]["classes"]
    assert (k["R"]["compared"], k["D"]["compared"]) == (2, 1), f"SYNK: 相关截图 2 篇、专门截图列 1 篇: {k}"
    wide, ded = roles["synk_wide"], roles["synk_ded"]
    assert set(wide["atts"][:6] + wide["shots"][:6]) <= set(calls) and not set(wide["atts"][6:] + wide["shots"][6:]) & set(calls), \
        "8 个附件、8 张相关截图: 只下载前 6 个"
    assert k["R"] == {"ambiguous": 1, "no_page": 1, "compared": 2} and i36["SYNK_phase1"]["decided"] == 0, \
        f"SYNK 8 个附件那篇: 第 1 个 0.95, 第 7、8 个没比、算缺了 → ambiguous, 不算判出来: {i36['SYNK_phase1']}"
    assert set(ded["shots"][:6]) <= set(calls) and not set(ded["shots"][6:] + ded["rel"]) & set(calls), \
        "专门截图列 8 张: 只下载前 6 张; 同一篇的相关截图不下载"
    i37 = rep["i37"]
    k = i37["RIO_phase1"]
    # 按 note_id 加种子排、同发布链接只留第一篇、取前 100 篇 (守卫自己再排一遍): 其中几篇是 self_copy 那 5 篇
    seen, plan = set(), []
    for n in sorted((n for n in w.notes if n["project_id"] == "RIO_phase1"), key=lambda n: M._rank(n["note_id"])):
        if n["publish_url"] not in seen:
            seen.add(n["publish_url"])
            plan.append(n)
    sc = sum(1 for n in plan[:100] if n["cols"]["笔记截图"][0]["file_token"] in roles["rio_self_copy"])
    assert len(plan) == 106 and 0 < sc <= 5, f"世界本身: RIO 去重后 106 篇、前 100 篇里有 self_copy: {len(plan)} {sc}"
    assert k["verdict"] == "own_image" and k["compared"] == 100 and k["counts"] == {"exposed": 100 - sc, "self_copy": sc}, \
        f"RIO: 106 篇只比 100 篇, 露出来 {100 - sc}、笔记截图就是图本身 {sc}: {k}"
    wide37 = roles["txq_wide"]
    assert set(wide37["atts"][:6] + wide37["shots"] + wide37["rel"]) <= set(calls) and not set(wide37["atts"][6:]) & set(calls), \
        "TXQ 8 张内容配图那篇: 只下载前 6 张, 第 7、8 张不下载"
    assert (i37["TXQ_phase1"]["verdict"], i37["TXQ_phase1"]["reason"], i37["TXQ_phase1"]["compared"]) == ("cannot_judge", "too_few", 11) \
        and i37["TXQ_phase1"]["counts"] == {"no_page": 11, "missing_att": 3}, \
        f"TXQ: 单图的 12 篇里两篇是同一篇, 比 11 篇; 两张图那两篇缺了第 2 张 (过了门槛的、谁都没过的)、8 张内容配图那篇第 7、8 张" \
        f"没比 (第 1 张 0.95), 都记 missing_att、不进分母: {i37['TXQ_phase1']}"
    assert i37["TXQ_phase1"]["related_side_evidence"] == {"missing_att": 2}, \
        f"TXQ 两张图那篇的相关截图对第 1 张 0.95、第 2 张拿不到, 8 张那篇的相关截图对第 1 张 0.95、第 7、8 张没比: 旁证也记 " \
        f"missing_att, 不是 exposed: {i37['TXQ_phase1']}"
    assert i36["TXQ_phase1"]["classes"] == {"D": {"ambiguous": 2, "no_page": 1, "compared": 3}} and \
        i36["TXQ_phase1"]["only_if_i37_own_image"], \
        f"TXQ 那两篇两张图的帖缺了第 2 张、8 张那篇第 7、8 张没比: 第 1 张过了门槛的 ambiguous, 谁都没过的照旧 no_page: " \
        f"{i36['TXQ_phase1']}"
    cut_rio = dict(got, cut={**got["cut"], ("RIO_phase1", "D"): "project_neg_over"})
    ex = {"aspect": 2.17, "atts": [R(0.93)]}
    v37 = M.finish_verdict(cut_rio, {}, {}, {}, {"RIO_phase1": [1]}, {"RIO_phase1": {"posts": [{"D": [ex], "R": []}] * 40,
                                                                                      "status": {}, "ended": "done"}}, {})
    assert (v37["i37"]["RIO_phase1"]["verdict"], v37["i37"]["RIO_phase1"]["reason"]) == ("cannot_judge", "project_neg_over"), \
        f"RIO 的笔记截图那一类校准判了 project_neg_over, I-37 也不判: {v37['i37']}"
    # ── I-37: 校准判了笔记截图那一类不行的, 一个文件都不下载 ──
    for what, thr, cut, word in (("RIO 的笔记截图那一类校准砍了", got["thr"], {**got["cut"], ("RIO_phase1", "D"): "project_neg_over"},
                                  "project_neg_over"),
                                 ("笔记截图那一类两档都判不了", {**got["thr"], ("D", "big"): "threshold_too_high",
                                                                ("D", "thumb"): "pos_near_threshold"}, got["cut"], "threshold_too_high")):
        l2 = M.build_calib_line(thr, got["orb"], cut, got["hits"], got["projects"], got["cap"])
        rc, text, rep, calls, _ = fake_run(M, w, ["--step", "verdict", "--calib=" + l2, "--projects", "RIO_phase1"])
        e = rep["i37"]["RIO_phase1"]
        assert rc == 0 and not rio_tokens & set(calls) and (e["verdict"], e["reason"]) == ("cannot_judge", word) and \
            e["skipped_before_download"] == {word: 100}, f"{what}: RIO 一个文件都不下载、判不了 ({word}): 下载了 " \
            f"{len(rio_tokens & set(calls))} 个, {e}"
    # ── 只校准了几个项目: 判定那一趟只判这几个, 别的一个文件都不下载 (not_calibrated) ──
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate", "--projects", "SYNA_phase1,SYND_phase1"])
    part = M.parse_calib_line(rep["calib_line"])[0]
    assert part["projects"] == ["SYNA_phase1", "SYND_phase1"], f"只校准两个项目, 那一行只记这两个: {part['projects']}"
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "verdict", "--calib=" + rep["calib_line"]])
    assert rc == 0 and set(calls) <= _tokens(w, "SYNA_phase1") | _tokens(w, "SYND_phase1"), "没校准的项目也下载了"
    for pid, e in rep["i36"].items():
        if pid in ("SYNA_phase1", "SYND_phase1"):
            continue
        assert (e["verdict"], e["reason"]) == ("cannot_judge", "not_calibrated") and e["skipped_before_download"].get("not_calibrated"), \
            f"{pid}: 校准那一趟没跑它, 判定不判: {e}"
    assert rep["i37"]["RIO_phase1"]["reason"] == "not_calibrated" and rep["i36"]["SYNA_phase1"]["verdict"] == "confirmed"
    # ── max_posts 只能调低: 写 999 也按写死的上限 ──
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate", "--max-posts", "999"])
    assert rep["projects"]["SYNM_phase1"]["R"]["compared"] == 60 and M.parse_calib_line(rep["calib_line"])[0]["cap"] == 60, \
        f"校准写 999 也是每类每项目 60 篇: {rep['projects']['SYNM_phase1']['R']}"
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "verdict", "--calib=" + line, "--max-posts", "999", "--projects",
                                              "SYNC_phase1,RIO_phase1"])
    assert (rep["i36"]["SYNC_phase1"]["stopped"], rep["i36"]["SYNC_phase1"]["classes"]["R"]["compared"]) == ("cap", 150) and \
        rep["i37"]["RIO_phase1"]["compared"] == 100, "判定写 999 也是多图帖 150 篇、I-37 100 篇"
    # ── 撞了时限: 校准不出那一行; 判定没跑完的判 incomplete ──
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "calibrate", "--max-minutes", "0.000001"])
    assert rc == 0 and rep["ended"] == "deadline" and rep["complete"] is False and rep["calib_line"] is None, \
        f"校准撞了时限: 不出校准结果那一行: {rep.get('ended')} {rep.get('complete')}"
    rc, text, rep, calls, _ = fake_run(M, w, ["--step", "verdict", "--calib=" + line, "--max-minutes", "0.000001", "--projects",
                                              "SYNA_phase1,RIO_phase1"])
    assert rep["ended"] == "deadline" and rep["i36"]["SYNA_phase1"]["reason"] == "incomplete" and \
        rep["i37"]["RIO_phase1"]["reason"] == "incomplete", f"判定撞了时限: incomplete: {rep.get('i36')} {rep.get('i37')}"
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
    return ("校准: 同账号不定门槛、35 篇没中才砍、抖音不下载、同链接一篇、60 篇封顶; 判定: 没有 / 抄错那一行什么都不做 (退出码 0); "
            "砍掉的、没校准的、I-37 那一类不行的都不下载; 三种停法、四种结论、a / b 两道关、I-37 (100 篇封顶)、前 6 个、专门截图列优先、"
            "缺了附件的算 ambiguous (I-37 记 missing_att、不进分母, 谁都没过的也是, 旁证一样)、8 个附件的第 7、8 个算缺 (I-36、I-37)、"
            "附件全是纹理太少的不进 compared、校准时唯一那一对出错的单图帖不算比过、"
            "999 也按上限、撞时限 incomplete; 自检没过 5、飞书拒 4、读库错 3、参数错 2; 输出全 ASCII、没有客户材料")


# ── §6 第二部分: 直接喂数 (不走 main) ─────────────────────────────────────────────────────────────
def _calib(M, thr: dict, orb=(False, False), projects=("P_phase1",)) -> dict:
    """thr = {"D.big": 0.8, ...} → 解好的「校准结果」(走 build_calib_line + parse_calib_line, 和生产一样)。"""
    full = {(c, t): thr.get(f"{c}.{t}", 0.8) for c in M.CLASSES for t in M.TIER_NAMES}
    got, why, _d = M.parse_calib_line(M.build_calib_line(full, dict(zip(M.CLASSES, orb)), {}, {}, list(projects), 60))
    assert why is None, why
    return got


def _neg(cls, big=0.30, thumb=0.30, orb=None, same=False, pid="P_phase1"):
    return {"project": pid, "cls": cls, "same_account": same, "big": big, "thumb": thumb, "orb": orb}


def _proj36(posts, negs=(), stopped="exhausted"):
    from collections import Counter
    return {"posts": list(posts), "neg": list(negs), "status": Counter(), "excluded": Counter(), "stopped": stopped}


def _shot(*atts, aspect=2.17, missing=0):
    d = {"aspect": aspect, "atts": list(atts)}
    if missing:
        d["missing"] = missing
    return d


def sec6b(M, c) -> str:
    from collections import Counter
    # ── 「不该对上」不配的几种对子 (Run.neg_pairs) ──
    run = M.Run(posts=[], download=lambda f: b"", workers=1, deadline=0,
                pair=lambda shot, att: {"aspect": 1.333, "big": (0.99, 0.9), "thumb": (0.3, 0.15), "orb": None})
    P = lambda **kw: M.Post(**{"project": "P_phase1", "cls": "R", "key": "k0", "sha": "", "account": "", **kw})   # noqa: E731
    A = lambda h: SimpleNamespace(low=False, dhash=h, aspect=1.333)                                                # noqa: E731
    a_full, a_empty = P(key="L1", sha="S1", account="ACC"), P(key="L9", sha="", account="")
    pairs = [
        ("同一个发布链接", a_full, P(key="L1", sha="S2", account="B"), (1 << 30) - 1, "same_link"),
        ("正文指纹一样", a_full, P(key="L2", sha="S1", account="B"), (1 << 30) - 1, "same_text"),
        ("同一张图 (哈希差 20 位)", a_full, P(key="L3", sha="S3", account="B"), (1 << 20) - 1, "same_image"),
        ("哈希差 21 位就不算同一张", a_full, P(key="L4", sha="S4", account="B"), (1 << 21) - 1, False),
        ("同一个账号: 照样算分, 单独记", a_full, P(key="L5", sha="S5", account="ACC"), (1 << 30) - 1, True),
        ("两边账号都是空的: 不算同一个账号", a_empty, P(key="L6", sha="", account=""), (1 << 30) - 1, False),
    ]
    for what, a, b, h, want in pairs:
        recs, exc = run.neg_pairs(a, [A(0)], [SimpleNamespace(aspect=2.17)], [(b, [A(h)])])
        if isinstance(want, str):
            assert not recs and exc == Counter({want: 1}), f"{what}: 不配 ({want}): {recs} {dict(exc)}"
        else:
            assert len(recs) == 1 and not exc and recs[0]["same_account"] is want and recs[0]["big"] == 0.99, \
                f"{what}: 要配上、同账号 = {want}: {recs} {dict(exc)}"
    # 两边都有拿不到的附件 (None: 下载失败、是视频、第 6 个以后补的): 同一张图那条跳过它, 不崩; 比得了的照样配
    run_n = M.Run(posts=[], download=lambda f: b"", workers=1, deadline=0,
                  pair=lambda shot, att: None if att is None else {"aspect": 1.333, "big": (0.99, 0.9), "thumb": (0.3, 0.15), "orb": None})
    try:
        recs, exc = run_n.neg_pairs(a_full, [A(0), None], [SimpleNamespace(aspect=2.17)],
                                    [(P(key="L7", sha="S7", account="B"), [A((1 << 30) - 1), None, None])])
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"反例那一对两边都有 None (拿不到的、第 6 个以后补的): 崩了 ({type(e).__name__})") from None
    assert len(recs) == 1 and not exc and recs[0]["big"] == 0.99 and not run_n.dl["pair_error"], \
        f"反例那一对两边都有 None: 照样配、不崩: {recs} {dict(exc)} {dict(run_n.dl)}"
    # B 帖两个附件, 兜底分数落在两档: 第 1 个大图一档 0.90 (没过 R.big 0.95)、第 2 个小图一档 0.88 (过了 R.thumb 0.85), 主做法都是
    # 0.20。每一档留最高的那条, 兜底开着时这对算过门槛; 判定那一趟 30 篇只有兜底 (小图一档 0.88) 认出来的 first + 30 对这样的反例
    # → neg_drift、不判 (原来只留分数最高的 (0.90, big) 一条, 小图那条丢了: over 0、I-36 confirmed; TV#323 复审)
    two_b = {"b1": {"aspect": 1.333, "big": (0.20, 0.9), "thumb": (0.20, 0.15), "orb": (0.90, "big", 0.9)},
             "b2": {"aspect": 1.333, "big": (0.20, 0.9), "thumb": (0.20, 0.15), "orb": (0.88, "thumb", 0.15)}}
    run_t = M.Run(posts=[], download=lambda f: b"", workers=1, deadline=0, pair=lambda shot, att: two_b[att.name])
    An = lambda n: SimpleNamespace(low=False, dhash=(1 << 30) - 1, aspect=1.333, name=n)                         # noqa: E731
    recs, exc = run_t.neg_pairs(P(project="VQ_phase1", key="La", sha="Sa", account="AA"), [A(0)], [SimpleNamespace(aspect=2.17)],
                                [(P(project="VQ_phase1", key="Lb", sha="Sb", account="BB"), [An("b1"), An("b2")])])
    cal_t = _calib(M, {"R.big": 0.95, "R.thumb": 0.85}, orb=(False, True), projects=("VQ_phase1",))
    thr_t = M.class_thresholds(cal_t, "R")
    assert len(recs) == 1 and not exc and M.neg_orbs(recs[0]) == [(0.90, "big", 0.9), (0.88, "thumb", 0.15)] and \
        M.neg_over(recs[0], thr_t, True) and not M.neg_over(recs[0], thr_t), \
        f"反例的 B 帖两个附件兜底落在两档: 每一档留一条、按那一档的门槛 (小图一档 0.88 过了 0.85), 兜底开着算过门槛: {recs} {dict(exc)}"
    orb_t = {"cls": "R", "shots": [_shot(R(0.20, thumb=0.20, orb=(0.88, "thumb", 0.15)), R(0.20, thumb=0.20))]}
    v = M.finish_verdict(cal_t, {"VQ_phase1": [1]}, {}, {"VQ_phase1": _proj36([orb_t] * 30, recs * 30)}, {}, {}, {"status": "ok"})
    nd, e = v["neg_drift"]["R"], v["i36"]["VQ_phase1"]
    assert (nd["pairs"], nd["over"], nd["bad"]) == (30, 30, True) and (e["verdict"], e["reason"]) == ("cannot_judge", "neg_drift"), \
        f"30 篇只有兜底 (小图一档) 认出来的 first + 30 对兜底落在两档的反例: neg_drift、I-36 不判: {nd} {e}"
    # ── 校准: 各道关接没接上 ──
    pos = lambda *atts, aspect=2.17: {"cls": "R", "shots": [_shot(*atts, aspect=aspect)]}   # noqa: E731
    per = {"CP_phase1": {"pos": [pos(R(0.95))] * 5 + [pos(R(0.97, aspect=2.17, implied=1.0))] * 3 +
                                [pos(R(0.5, orb=(0.95, "big", 0.9)))] * 2,
                         "neg": [_neg("R")] * 50 + [_neg("R", orb=(0.90, "big", 1.0))] + [_neg("D", big=0.88)] * 10 +
                                [_neg("D", orb=(0.95, "big", 1.0), same=True)] * 2 + [_neg("D", orb=(0.92, "big", 1.0), same=True)] +
                                [_neg("R", orb=(0.99, "big", 1.0), same=True)],
                         "status": Counter(), "excluded": Counter({"same_text": 2}), "ended": "done"},
           "CR_phase1": {"pos": [pos(R(0.3))] * 36, "neg": [], "status": Counter(), "excluded": Counter(), "ended": "done"},
           "CD_phase1": {"pos": [{"cls": "D", "shots": [_shot(R(0.3))]}] * 36, "neg": [], "status": Counter(),
                         "excluded": Counter(), "ended": "done"}}
    out = M.finish_calibration(per, {"status": "ok"})
    assert out["classes"]["D"]["thresholds"] == {"big": 0.93, "thumb": 0.8} and out["classes"]["R"]["thresholds"] == {"big": 0.8, "thumb": 0.8}, \
        f"每类用自己那一组定门槛 (D 的反例 0.88 → 0.93, 不碰 R): {out['classes']['D']['thresholds']} {out['classes']['R']['thresholds']}"
    got = M.parse_calib_line(out["calib_line"])[0]
    assert got["orb"] == {"D": True, "R": False}, f"R 的反例里兜底过了门槛: R 不用兜底: {got['orb']}"
    assert got["hits"] == {("R", "CP_phase1"): (5, 10), ("R", "CR_phase1"): (0, 36), ("D", "CD_phase1"): (0, 36)}, \
        f"命中: self_copy 不算、兜底不能用时兜底认出来的不算: {got['hits']}"
    assert got["cut"] == {("CR_phase1", "R"): "no_hit_calib"}, f"no_hit_calib 只砍相关截图那一类 (D 的 0/36 不砍): {got['cut']}"
    assert out["projects"]["CP_phase1"]["R"]["self_copy"] == 3 and out["projects"]["CP_phase1"]["excluded_neg"] == {"same_text": 2}
    assert out["classes"]["D"]["same_account"] == {"pairs": 3, "over": 2} and out["classes"]["R"]["same_account"] == {"pairs": 1, "over": 0}, \
        f"同账号那一数按这一类的兜底开关: D 兜底能用, 兜底 0.95 的 2 对过 D 的门槛 0.93 (0.92 那对不过); R 兜底不能用, 兜底 0.99 的不算: " \
        f"D {out['classes']['D']['same_account']} R {out['classes']['R']['same_account']}"
    # 这一类兜底不能用 (反例里有兜底过门槛的: 小图那一档那条 0.99), 这个项目自己那一组只有兜底过门槛: 项目那一数按这一类的兜底开关,
    # 兜底的分数不看 → 0 对、不砍 (兜底开着数是 2/202, 会砍成 project_neg_over: 判定里用不上的兜底分数砍了项目; TV#323 复审)
    po = {"PA_phase1": {"pos": [pos(R(0.97))] * 40,
                        "neg": [_neg("R", pid="PA_phase1")] * 200 + [_neg("R", orb=[(0.50, "big", 1.0), (0.99, "thumb", 0.15)], pid="PA_phase1")] * 2,
                        "status": Counter(), "excluded": Counter(), "ended": "done"}}
    out = M.finish_calibration(po, {"status": "ok"})
    e = out["projects"]["PA_phase1"]["R"]
    assert out["classes"]["R"]["orb"] == {"usable": False, "neg_over": 2} and (e["neg_pairs"], e["neg_over"], e["cut"]) == (202, 0, None) and \
        M.parse_calib_line(out["calib_line"])[0]["cut"] == {}, \
        f"兜底不能用的类, 项目自己那一组只有兜底过门槛: 不看兜底 (0 对、不砍): orb {out['classes']['R']['orb']} 项目 {e}"
    band = {"CB_phase1": {"pos": [pos(R(0.82))] * 10, "neg": [_neg("R")] * 20, "status": Counter(), "excluded": Counter(),
                          "ended": "done"}}
    out = M.finish_calibration(band, {"status": "ok"}, 20)
    got = M.parse_calib_line(out["calib_line"])[0]
    assert got["thr"][("R", "big")] == got["thr"][("R", "thumb")] == "pos_near_threshold" and got["cap"] == 20, \
        f"「应该对上」全挨着门槛: 这一类两档都判不了: {got['thr']}"
    # ── 判定 A: 用的是这一类、提过之后的门槛; 兜底不能用就不用; 同账号不算 neg_drift; 相关截图只当旁证 ──
    cal = _calib(M, {"D.big": 0.90, "D.thumb": 0.90}, projects=("VO_phase1", "VD_phase1", "VS_phase1", "RIO_phase1"))
    r_ = lambda big, cls="R": {"cls": cls, "shots": [_shot(R(big[0]), R(big[1]))]}   # noqa: E731
    per36 = {"VO_phase1": _proj36([{"cls": "R", "shots": [_shot(R(0.5, orb=(0.95, "big", 0.9)), R(0.3))]}] * 25),
             "VD_phase1": _proj36([r_((0.85, 0.30), "D")] * 25, [_neg("D")] * 100 + [_neg("D", big=0.97, same=True)] * 20),
             "VS_phase1": _proj36([r_((0.80, 0.90))] * 10 + [r_((0.83, 0.30))] * 25, [_neg("R")] * 100)}
    plan = {k: [1] for k in per36}
    p37 = {"RIO_phase1": {"posts": [{"D": [_shot(R(0.30))], "R": [_shot(R(0.93))]}] * 40, "status": {}, "ended": "done"}}
    v = M.finish_verdict(cal, plan, {}, per36, {"RIO_phase1": [1]}, p37, {"status": "ok"})
    k = v["i36"]
    assert k["VO_phase1"]["classes"]["R"].get("no_page") == 25, f"兜底不能用 (orb R:0): 只有兜底认出来的不算: {k['VO_phase1']}"
    assert k["VD_phase1"]["classes"]["D"].get("no_page") == 25, f"D 类门槛 0.90: 0.85 不过 (不能拿 R 类的 0.80): {k['VD_phase1']}"
    th = v["thresholds"]["R"]
    assert th["big"]["final"] == 0.85 and th["thumb"]["final"] == 0.8, \
        f"同篇第二名 (最高分正好比门槛高 0.10、在第 2 个附件上) 把大图一档提到 0.85, 小图一档不动: {th}"
    assert (k["VS_phase1"]["classes"]["R"].get("other"), k["VS_phase1"]["classes"]["R"].get("no_page"), k["VS_phase1"]["reason"]) == \
        (10, 25, "too_few_decided"), f"判定用提过的门槛 0.85: 0.83 的那 25 篇不算 (按 0.80 就是 35 篇判出来): {k['VS_phase1']}"
    assert v["neg_drift"]["D"]["bad"] is False and v["neg_drift"]["D"]["same_account_over"] == 20, \
        f"同账号的 20 对过了门槛也不算 neg_drift: {v['neg_drift']['D']}"
    e = v["i37"]["RIO_phase1"]
    assert e["counts"] == {"no_page": 40} and e["related_side_evidence"] == {"exposed": 40} and e["verdict"] == "not_own", \
        f"I-37 只看笔记截图; 相关截图只当旁证: {e}"
    # ── 判定 B: neg_drift 挡 I-36 那一类、挡 I-37 ──
    cal = _calib(M, {}, projects=("VR_phase1", "RIO_phase1"))
    per36 = {"VR_phase1": _proj36([r_((0.95, 0.30))] * 25, [_neg("R")] * 100 + [_neg("R", big=0.85)] * 3 +
                                  [_neg("D")] * 100 + [_neg("D", big=0.85)] * 3)}
    p37 = {"RIO_phase1": {"posts": [{"D": [_shot(R(0.93))], "R": []}] * 40, "status": {}, "ended": "done"}}
    v = M.finish_verdict(cal, {"VR_phase1": [1]}, {}, per36, {"RIO_phase1": [1]}, p37, {"status": "ok"})
    assert (v["i36"]["VR_phase1"]["verdict"], v["i36"]["VR_phase1"]["reason"]) == ("cannot_judge", "neg_drift"), \
        f"判定那一趟自己的反例 3/103 过门槛: 这一类不判: {v['i36']['VR_phase1']}"
    assert (v["i37"]["RIO_phase1"]["verdict"], v["i37"]["RIO_phase1"]["reason"]) == ("cannot_judge", "neg_drift"), \
        f"笔记截图那一类 neg_drift: I-37 也不判: {v['i37']['RIO_phase1']}"
    # ── 判定 B2: 兜底开着的类, 判定那一趟的反例里兜底过了门槛的也算 neg_drift (Codex 在 TV#323 的探针: 30 篇只有兜底认出来的
    #    first + 30 对别的账号的反例, 主做法 0.20、兜底 0.99; 原来 over 0、I-36 confirmed); 兜底关着的类不算 ──
    orb_first = {"cls": "R", "shots": [_shot(R(0.20, thumb=0.20, orb=(0.95, "big", 0.9)), R(0.20, thumb=0.20))]}
    negs_q = [_neg("R", big=0.20, thumb=0.20, orb=(0.99, "big", 1.0))] * 30 + \
        [_neg("R", big=0.20, thumb=0.20, orb=(0.99, "big", 1.0), same=True)] * 5

    def probe(orb_r: bool) -> tuple:
        cal_q = _calib(M, {}, orb=(False, orb_r), projects=("VQ_phase1",))
        v_ = M.finish_verdict(cal_q, {"VQ_phase1": [1]}, {}, {"VQ_phase1": _proj36([orb_first] * 30, negs_q)}, {}, {}, {"status": "ok"})
        return v_["neg_drift"]["R"], v_["i36"]["VQ_phase1"]
    nd, e = probe(True)
    assert (nd["pairs"], nd["over"], nd["bad"]) == (30, 30, True) and (e["verdict"], e["reason"]) == ("cannot_judge", "neg_drift"), \
        f"兜底开着: 30 对反例兜底 0.99 都算过门槛 → neg_drift, I-36 不判 (不能凭 30 篇只有兜底认出来的 first 判 confirmed): {nd} {e}"
    assert (nd["same_account_pairs"], nd["same_account_over"]) == (5, 5), f"兜底开着: 同账号的 5 对兜底 0.99 也数进同账号那一数: {nd}"
    nd, e = probe(False)
    assert (nd["pairs"], nd["over"], nd["bad"], nd["same_account_over"]) == (30, 0, False, 0) and \
        (e["classes"]["R"].get("no_page"), e["reason"]) == (30, "too_few_decided"), \
        f"兜底关着: 反例兜底的分数不算 (over 0、同账号 0), 只有兜底认出来的 30 篇是 no_page: {nd} {e}"
    # ── 判定 B3: neg_drift 按抄进来的门槛数, 不按同篇第二名提过的 (docs/36 第 3 节第 4 条「过抄进来的门槛」): 10 篇第 1 个附件 0.80、
    #    第 2 个 0.90, 把 R 大图一档从 0.80 提到 0.85; 3 对反例 0.82 落在两个门槛中间, 照样算 (3/103 → neg_drift) ──
    cal = _calib(M, {}, projects=("VG_phase1",))
    v = M.finish_verdict(cal, {"VG_phase1": [1]}, {},
                         {"VG_phase1": _proj36([r_((0.80, 0.90))] * 10 + [r_((0.95, 0.30))] * 25, [_neg("R")] * 100 + [_neg("R", big=0.82)] * 3)},
                         {}, {}, {"status": "ok"})
    th, nd = v["thresholds"]["R"]["big"], v["neg_drift"]["R"]
    assert (th["copied"], th["final"]) == (0.8, 0.85) and (nd["pairs"], nd["over"], nd["bad"]) == (103, 3, True) and \
        (v["i36"]["VG_phase1"]["verdict"], v["i36"]["VG_phase1"]["reason"]) == ("cannot_judge", "neg_drift"), \
        f"同篇第二名把门槛提到 0.85, 反例 0.82 照样按抄进来的 0.80 算过门槛: 门槛 {th} neg_drift {nd} I-36 {v['i36']['VG_phase1']}"
    # ── 判定 C: 两档都提过 0.95 → sibling_too_close; 撞了时限 → incomplete ──
    cal = _calib(M, {}, projects=("VT_phase1", "VU_phase1"))
    tt = {"cls": "D", "shots": [_shot(R(0.99, thumb=0.99), R(0.95, thumb=0.95))]}
    v = M.finish_verdict(cal, {"VT_phase1": [1], "VU_phase1": [1]}, {},
                         {"VT_phase1": _proj36([tt] * 25), "VU_phase1": _proj36([r_((0.95, 0.30))] * 25, stopped="deadline")},
                         {}, {}, {"status": "ok"})
    assert v["i36"]["VT_phase1"]["reason"] == "sibling_too_close", f"两档都提过 0.95: {v['i36']['VT_phase1']}"
    assert v["i36"]["VU_phase1"]["reason"] == "incomplete", f"撞了时限没跑完: incomplete: {v['i36']['VU_phase1']}"
    # ── 判定 D: I-37 篇数够的时候, missing_att 只报数 (不进分子、不进 self_copy 的占比、不进分母, 撞了时限也不进);
    #    self_copy_phone 照样进分母 ──
    cal = _calib(M, {}, projects=("RIO_phase1",))

    def i37(d_shots, ended="done"):
        p37 = {"RIO_phase1": {"posts": [{"D": [d], "R": []} for d in d_shots], "status": {}, "ended": ended}}
        return M.finish_verdict(cal, {}, {}, {}, {"RIO_phase1": [1]}, p37, {"status": "ok"})["i37"]["RIO_phase1"]
    am = _shot(R(0.95), None, missing=1)        # 第 1 个过了门槛、第 2 个拿不到: ambiguous_missing
    nm = _shot(R(0.40), None, missing=1)        # 谁都没过、第 2 个拿不到: no_page_missing
    nop = _shot(R(0.30))
    e = i37([am] * 20 + [nm] * 10 + [nop] * 30)
    assert e["counts"] == {"missing_att": 30, "no_page": 30} and \
        (e["compared"], e["exposed_lower"], e["self_copy_share"], e["verdict"]) == (30, 0.0, 0.0, "not_own"), \
        f"30 篇缺了附件 (20 篇过了门槛、10 篇谁都没过) + 30 篇 no_page: 分母 30、露出来 0、self_copy 占 0、not_own: {e}"
    e = i37([am] * 5 + [nop] * 5, ended="deadline")
    assert (e["verdict"], e["reason"], e["compared"], e["counts"]) == ("cannot_judge", "incomplete", 5, {"missing_att": 5, "no_page": 5}), \
        f"撞了时限: 分母照样不算 missing_att (5, 不是 10): {e}"
    phone = _shot(R(0.97, aspect=2.17, implied=1.0))      # 内容配图本身是手机屏比例, 笔记截图就是它
    e = i37([phone] * 30 + [nop] * 10)
    assert e["counts"] == {"self_copy_phone": 30, "no_page": 10} and (e["compared"], e["self_copy_share"], e["verdict"]) == (40, 0.0, "not_own"), \
        f"self_copy_phone 两种都不算, 但进分母 (30 + 10 = 40): {e}"
    # ── 判定 E: 相关截图的旁证用相关截图那一类的门槛和兜底设置 (D 0.80 / R 0.90; 兜底 D 能用、R 不能用), 只看相关截图 ──
    cal = _calib(M, {"D.big": 0.80, "D.thumb": 0.80, "R.big": 0.90, "R.thumb": 0.90}, orb=(True, False), projects=("RIO_phase1",))
    p37 = {"RIO_phase1": {"posts": [{"D": [nop], "R": [_shot(R(0.85))]},                         # 0.85: 过 D 的 0.80、不过 R 的 0.90
                                    {"D": [nm], "R": [nop]},                                     # 笔记截图缺了附件, 相关截图谁都没过
                                    {"D": [nop], "R": [_shot(R(0.5, orb=(0.95, "big", 0.9)), R(0.3))]}],   # 只有兜底认出来
                          "status": {}, "ended": "done"}}
    e = M.finish_verdict(cal, {}, {}, {}, {"RIO_phase1": [1]}, p37, {"status": "ok"})["i37"]["RIO_phase1"]
    assert e["related_side_evidence"] == {"no_page": 3} and e["counts"] == {"no_page": 2, "missing_att": 1}, \
        f"旁证用 R 类的门槛 (0.85 不过 0.90)、R 类的兜底设置 (不能用), 只看相关截图 (笔记截图缺了附件不算进旁证): {e}"
    # ── 一个文件出错不让整趟崩 (下载回来了, 解图 / 比的时候炸了) ──
    def boom(*_a):
        raise RuntimeError(TEXT_CANARY)
    run = M.Run(posts=[], download=lambda f: b"x", workers=1, deadline=0,
                prepare_att=lambda b, f: boom() if f["file_token"] == "a2" else SimpleNamespace(low=False, dhash=0, aspect=1.0),
                prepare_shot=lambda b, f: boom() if f["file_token"] == "s1" else SimpleNamespace(aspect=2.0), pair=boom)
    f = lambda t: {"file_token": t, "type": "image/png", "name": "x.png"}   # noqa: E731
    got = run.fetch(M.Post(atts=[f("a1"), f("a2")]), [f("s1"), f("s2")])
    assert got["status"] == "ok" and got["atts"][1] is None and len(got["shots"]) == 1, f"第 2 个附件、第 1 张截图炸了: 跳过它们: {got}"
    rec = run.shot_records(got["shots"][0], got["atts"])
    assert rec["atts"] == [None, None] and rec["missing"] == 2 and (run.dl["att_error"], run.dl["shot_error"], run.dl["pair_error"]) == (1, 1, 1), \
        f"只记写死的词: {dict(run.dl)}"
    assert TEXT_CANARY not in json.dumps(dict(run.dl))
    # ── 纹理太少的附件 (比的时候回 None、没出错) 不算缺了对手; 是视频的算缺 ──
    hi = {"aspect": 1.333, "big": (0.95, 0.9), "thumb": (0.30, 0.15), "orb": None}
    run = M.Run(posts=[], download=lambda f: b"x", workers=1, deadline=0,
                prepare_att=lambda b, f: SimpleNamespace(low=f["file_token"] == "a2", dhash=0, aspect=1.333),
                prepare_shot=lambda b, f: SimpleNamespace(aspect=2.17), pair=lambda shot, att: None if att.low else hi)
    got = run.fetch(M.Post(atts=[f("a1"), f("a2")]), [f("s1")])
    rec = run.shot_records(got["shots"][0], got["atts"])
    assert rec["atts"] == [hi, None] and rec["missing"] == 0 and not run.dl["pair_error"], \
        f"第 2 个附件纹理太少: 不算缺了对手 (missing 0): {rec} {dict(run.dl)}"
    assert M.classify_shot(rec, {"big": 0.80, "thumb": 0.85}, False) == ("first", "big"), "纹理太少的附件不当对手, 第 1 个照样判出来"
    got = run.fetch(M.Post(atts=[f("a1"), {"file_token": "v2", "type": "video/mp4", "name": "x.mp4"}]), [f("s1")])
    rec = run.shot_records(got["shots"][0], got["atts"])
    assert got["status"] == "ok" and rec["missing"] == 1 and run.dl["video"] == 1 and \
        M.classify_shot(rec, {"big": 0.80, "thumb": 0.85}, False) == ("ambiguous_missing", "big"), \
        f"第 2 个附件是视频: 算缺了对手: {rec} {dict(run.dl)}"
    # ── 7 个附件的帖 (build_posts → Run.fetch): 只下载前 6 个, 第 7 个补 None、算缺了; 第 1 个 0.95 也只是 ambiguous_missing ──
    w7 = World(M)
    p7 = w7.post("P_phase1", 7, 1)
    posts7, _ = M.build_posts(w7.sources, w7.notes, None)
    got7: list = []
    run = M.Run(posts=posts7, download=lambda f: got7.append(f["file_token"]) or b"x", workers=1, deadline=0,
                prepare_att=lambda b, f: SimpleNamespace(token=f["file_token"], low=False, dhash=0, aspect=1.333),
                prepare_shot=lambda b, f: SimpleNamespace(aspect=2.17),
                pair=lambda shot, att: hi if att.token == p7["atts"][0] else {**hi, "big": (0.30, 0.9)})
    post7 = posts7[0]
    got = run.fetch(post7, post7.shots)
    rec = run.shot_records(got["shots"][0], got["atts"])
    assert (len(posts7), len(post7.atts), post7.n_files, got7) == (1, 6, 7, p7["atts"][:6] + p7["shots"]) and \
        len(got["atts"]) == 7 and got["atts"][6] is None and rec["missing"] == 1 and \
        M.classify_shot(rec, {"big": 0.80, "thumb": 0.85}, False) == ("ambiguous_missing", "big"), \
        f"7 个附件: 只下载前 6 个、第 7 个补 None (算缺了一个), 第 1 个 0.95 也只是 ambiguous_missing: 帖 {len(posts7)} 篇、" \
        f"atts {len(post7.atts)}、n_files {post7.n_files}、比的 {len(got['atts'])} 个、缺 {rec['missing']}"
    # ── 截图的形状、只认几种格式 (真解图) ──
    import numpy as np
    from PIL import Image

    def img(w_, h_, fmt="PNG"):
        buf = io.BytesIO()
        Image.fromarray((np.random.default_rng(w_ * 7 + h_).random((h_, w_)) * 255).astype(np.uint8)).save(buf, format=fmt)
        return buf.getvalue()
    for what, (w_, h_) in (("2×2048 的细条", (2, 2048)), ("2048×3 的扁条", (2048, 3)), ("20×20 的小图", (20, 20)),
                          ("比 4:1 还扁", (2048, 500))):
        try:
            M.decode_gray(img(w_, h_), M.SHOT_LONG, shot=True)
            raise AssertionError(f"截图是{what}: 要 bad_shape, 实际解开了")
        except M.CoverError as e:
            assert e.status == "bad_shape", f"截图是{what}: 要 bad_shape, 实际 {e.status}"
    try:
        M.Run(posts=[], download=None, workers=1, deadline=0).prepare_shot(img(20, 20), f("s"))   # 小图: 没查形状也很快
        raise AssertionError("生产的截图解法没查形状 (shot=True)")
    except M.CoverError as e:
        assert e.status == "bad_shape", e.status
    g = M.decode_gray(img(720, 6000, "JPEG"), M.SHOT_LONG, shot=True)
    assert g.shape == (2048, 512), f"720×6000 的长截图只留最上面 4 倍宽 (720×2880), 再缩到 512×2048: {g.shape}"
    assert M.decode_gray(img(2048, 600), M.SHOT_LONG, shot=True).shape == (600, 2048), "横着的数据后台截图 (不到 4:1) 照样比"
    assert M.decode_gray(img(2, 2048), M.ATT_LONG).shape == (1024, 1), "附件不查形状 (中间那块纹理太少自己会记 low_texture)"
    # 128×640 的图原样放进截图列 (生产的解图、真比法): 比的是截下来的最上面 128×512, self_copy 看截之前整张的宽高比 5.0
    # (原来用截下来那一段的 4.0, 和附件的 5.0 差 20%, 认不成 self_copy、记 first, I-37 里算成露出来; Codex 在 TV#323 提的)
    tall_b = enc(scene(57, 0, size=(128, 640)), "PNG")
    run = M.Run(posts=[], download=lambda f: b"", workers=1, deadline=0)
    shot = run.prepare_shot(tall_b, f("s"))
    rec = run.shot_records(shot, [run.prepare_att(tall_b, f("a1")), run.prepare_att(enc(scene(58, 0, size=(128, 640)), "PNG"), f("a2"))])
    assert shot.gray.shape == (512, 128) and shot.aspect == 5.0 and rec["aspect"] == 5.0, \
        f"128×640 的截图: 比的是截下来的 128×512, 宽高比用截之前的 5.0: 比的 {shot.gray.shape}、宽高比 {shot.aspect}"
    got = M.classify_shot(rec, {"big": M.FLOOR, "thumb": M.FLOOR}, False)
    assert got == ("self_copy_phone", "big") and M.aggregate_i37([got[0]]) == "self_copy_phone", \
        f"128×640 的图原样当截图: self_copy_phone (I-37 不算露出来), 实际 {got}, 大图一档 {[r and r['big'] for r in rec['atts']]}"
    # EXIF 方向 6 存的 800×600 JPEG (显示出来是 600×800 竖的) 原样当截图、又是第 1 个附件: 截之前的宽高比要在按 EXIF 摆正之后量,
    # 1.333 (摆正之前量是 0.75, 和附件的 1.333 对不上, 认不成 self_copy、记 first, I-37 里算成露出来; TV#323 复审)
    exif6 = Image.Exif()
    exif6[0x0112] = 6
    rot_b = enc(scene(57, 0, size=(800, 600)), "JPEG", exif=exif6.tobytes())
    shot = run.prepare_shot(rot_b, f("s"))
    rec = run.shot_records(shot, [run.prepare_att(rot_b, f("a1")),
                                  run.prepare_att(enc(scene(58, 0, size=(800, 600)), "JPEG", exif=exif6.tobytes()), f("a2"))])
    got = M.classify_shot(rec, {"big": M.FLOOR, "thumb": M.FLOOR}, False)
    assert shot.gray.shape == (800, 600) and abs(shot.aspect - 800 / 600) < 1e-9 and got == ("self_copy", "big"), \
        f"EXIF 转过的 800×600 原样当截图: 宽高比按摆正之后的 1.333、self_copy: 比的 {shot.gray.shape}、宽高比 {shot.aspect:.3f}、实际 {got}"
    for fmt, want in (("BMP", "decode_failed"), ("TIFF", "decode_failed"), ("WEBP", None), ("GIF", None)):
        try:
            M.decode_gray(img(64, 48, fmt), M.ATT_LONG)
            got = None
        except M.CoverError as e:
            got = e.status
        assert got == want, f"{fmt}: 要 {want or '解开'}, 实际 {got or '解开了'} (只认 JPEG / PNG / WEBP / GIF, 不看声明的类型)"
    return ("不配的对子 6 种 (同链接 / 同指纹 / 同一张图 / 账号空的), 两边有 None 不崩; 校准、判定的关都接上了 (分类定门槛、兜底、"
            "self_copy、no_hit_calib、挨着门槛、提过的门槛、两档分开、sibling_too_close、neg_drift、旁证、incomplete; I-37 的 "
            "missing_att 不进分子 / 占比 / 分母, self_copy_phone 进分母; 旁证用相关截图那一类的门槛、兜底设置、只看相关截图); "
            "一个文件炸了不崩; 纹理太少的附件不算缺、是视频的算缺、7 个附件的第 7 个算缺; "
            "兜底开着的类 neg_drift / 同账号那一数算兜底过门槛的 (Codex 的探针; 兜底落在两档的也算); 兜底不能用的类项目那一数不看兜底; "
            "neg_drift 按抄进来的门槛; 截图形状、长截图和 EXIF 转过的截图 self_copy 用截之前 (摆正之后) 的宽高比、只认四种格式")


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
    for sc in (r1["selfcheck"], r2["selfcheck"]):
        assert sc["status"] == "ok" and sc["pages_ok"] == sc["flips_ok"] == sc["pages"] and sc["copies_ok"] == sc["copies"] and \
            sc["page_misses_allowed"] == 0, f"真图的自检每一页都认对、每一张翻转都不过、每一张原样缩放的都是 self_copy: {sc}"
    assert r1["projects"]["REALR_phase1"]["R"]["hits"] == 4 and r1["projects"]["REALD_phase1"]["D"]["hits"] == 3, \
        f"真图的单图帖都认出来 (含 HEIC): {r1['projects']}"
    assert r1["calib_line"] and r2["calib"]["line"] == r1["calib_line"]
    k = r2["i36"]["REALR_phase1"]["classes"]["R"]
    assert (k.get("first"), k.get("other")) == (2, 1), f"真图的多图帖: 两篇第 1 个、一篇第 2 个: {k}"
    return f"真解图、真比、真自检: 校准认出 7/7 篇单图帖 (含 HEIC), 判定认对 3/3 篇多图帖; 下载 {real_run()[1]} 个文件, 输出没有客户材料"


# ── §7 第二部分: 真的自检真的会红 ─────────────────────────────────────────────────────────────────
@functools.lru_cache(maxsize=None)
def sc_bytes() -> tuple:
    return tuple(enc(scene(200 + i)) for i in range(3))


def _selfcheck(Mx, n: int) -> dict:
    imgs = sc_bytes()
    run = Mx.Run(posts=[], download=lambda f: imgs[int(f["file_token"][1:])], workers=1, deadline=0)
    return Mx.selfcheck(run, [{"file_token": f"t{i}", "type": "image/jpeg", "name": "x.jpg"} for i in range(n)])


SC_BREAKS = {"解图不按 EXIF 摆正": ("                im = ImageOps.exif_transpose(im)\n", ""),
             "合成页面忘了翻转": ("    if flip:\n        img = img.transpose(Image.FLIP_LEFT_RIGHT)\n", "")}


def sec7b(M, c) -> str:
    mods = {}
    for what, (old, new) in SC_BREAKS.items():
        assert c.src.count(old) == 1, f"自检那几条的原文 ({what}) 在脚本里出现 {c.src.count(old)} 次, 要 1 次: 脚本改了就把这里一起改"
        mods[what] = _load(c.src.replace(old, new), "sc" + hashlib.md5(what.encode()).hexdigest()[:6])
    imgs = sc_bytes()
    shot = enc(detail(scene(200), 1), "PNG")
    notes = [{"note_id": f"{CANARY}-sc-{i}", "project_id": "REALS_phase1", "account_id": "", "platform": "xiaohongshu",
              "publish_url": "", "content_sha": "", "cols": {"笔记配图": [{"file_token": f"t{i}", "type": "image/jpeg"}],
                                                             "相关截图": [{"file_token": "shot", "type": "image/png"}]}}
             for i in range(2)]
    calls: list = []

    class St:
        def sources(self):
            return [{"note_id": n["note_id"], "project_id": "REALS_phase1", "source_column": "笔记配图", "n_files": 1} for n in notes]

        def notes(self, projects):
            return [dict(n) for n in notes]

    def main_rc5():
        def dl(f):
            calls.append(f["file_token"])
            return shot if f["file_token"] == "shot" else imgs[int(f["file_token"][1:])]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mods["解图不按 EXIF 摆正"].main(["--step", "calibrate", "--workers", "1"], store=St(), download=dl, env={})
        return rc, buf.getvalue()
    def self_score(seed):
        g = M.decode_gray(enc(scene(seed)), M.ATT_LONG)
        return seed, M.tier_score(M.Shot(M.decode_gray(M.synth_copy(g), M.SHOT_LONG, shot=True)), M.Att(g), "big")[0]
    with ThreadPoolExecutor(max_workers=4) as ex:
        jobs = [ex.submit(_selfcheck, M, 3), ex.submit(_selfcheck, mods["解图不按 EXIF 摆正"], 2),
                ex.submit(_selfcheck, mods["合成页面忘了翻转"], 2), ex.submit(main_rc5)]
        selfs = list(ex.map(self_score, (0, 116, 166)))
        green, noexif, noflip, (rc, text) = [j.result() for j in jobs]
    for seed, v in selfs:
        assert v >= 0.95, f"种子 {seed} 的图原样缩放、重压, 对它自己只有 {v} (细搜跨过了真宽度; 按整数像素宽试是 0.997 上下)"
    assert green["status"] == "ok" and green["pages"] == green["pages_ok"] == green["flips_ok"] == 3 and \
        green["copies"] == green["copies_ok"] == 3 and green["page_misses_allowed"] == 0, f"没改坏的自检: 全对: {green}"
    assert noexif["status"] == "failed" and (noexif["pages"], noexif["pages_ok"], noexif["page_misses_allowed"]) == (2, 1, 0), \
        f"解图不按 EXIF 摆正: 转了 90° 存的那一页认不出, 不满 20 页一页都不容 → 没过: {noexif}"
    assert noflip["status"] == "failed" and noflip["flips_ok"] == 0, f"翻转了也对得上: 没过: {noflip}"
    rep = json.loads(text)
    assert rc == 5 and rep["status"] == "selfcheck_failed" and "classes" not in rep and "calib_line" not in rep and \
        "shot" not in calls, f"真自检没过: 退出码 5、什么都不判、不再下载截图: {rc} {rep.get('status')} {calls}"
    _no_leak("自检没过", text)
    return ("真的自检: 没改坏的全对; 解图不按 EXIF 摆正、翻转了也对得上 → 没过、退出码 5、什么都不判; 原样缩放的图对它自己都过 0.95 "
            "(细搜按整数像素宽)")



def _once(fn, seen: dict):
    """同样的参数只算一遍。只给下面那一节的解图和打分用: 都是给什么算什么 (没有随机、不看时间), 那几遍自检跑的又是同一批图。
    图和附件按内容认 (各遍重新解出来的是新对象), 截图按对象认 (decode_shot 自己也走这里, 同一张图回的是同一个)。"""
    def key(v):
        if isinstance(v, bytes):
            return hashlib.sha256(v).digest()
        if hasattr(v, "frame"):                 # Att: 显示框和整张的大小定了, 打分就定了
            return v.h, v.w, hashlib.sha256(v.frame.tobytes()).digest()
        return v if isinstance(v, (str, int, float, bool)) else id(v)

    def once(*args):
        k = (fn.__name__, *map(key, args))
        if k not in seen:
            seen[k] = args, fn(*args)           # 参数一起留着: 对象不放掉, id 就不会被别人用
        return seen[k][1]
    return once


def sec7c(M, c) -> str:
    """满 20 页的自检 (12-03): 容 2 页认不出, 第 3 页就不过; 解图不按 EXIF 摆正错的是转过的那一半 (10 页), 照样不过;
    认不出的页按「认成什么 | 转没转过」计数。"""
    n = M.SELFCHECK_PAGES + 1
    imgs = tuple(enc(scene(300 + i)) for i in range(n))
    seen: dict = {}                              # 只在这一节、只给没另外改过的那份 (M) 用

    def run_sc(Mx, miss_first: int = 0) -> dict:
        orig = Mx.classify_shot
        heavy = {name: getattr(Mx, name) for name in ("decode_shot", "tier_score")}
        left = [miss_first]

        def classify(item, thr, orb_ok):
            if len(item["atts"]) == 2 and left[0] > 0:       # 只动合成页那几次 (原样缩放的那几次只有 1 个附件)
                left[0] -= 1
                return "none", None
            return orig(item, thr, orb_ok)
        Mx.classify_shot = classify
        if Mx is M:
            for name, fn in heavy.items():
                setattr(Mx, name, _once(fn, seen))
        try:
            run = Mx.Run(posts=[], download=lambda f: imgs[int(f["file_token"][1:])], workers=1, deadline=0)
            return Mx.selfcheck(run, [{"file_token": f"t{i}", "type": "image/jpeg", "name": "x.jpg"} for i in range(n)])
        finally:
            Mx.classify_shot = orig
            for name, fn in heavy.items():
                setattr(Mx, name, fn)
    old, new_ = SC_BREAKS["解图不按 EXIF 摆正"]
    noexif_mod = _load(c.src.replace(old, new_), "sc7c" + hashlib.md5(b"noexif").hexdigest()[:6])
    # 一遍一遍跑、当场判: 前面那遍已经红了就不跑后面的
    green = run_sc(M)
    n_scored = len(seen)
    assert green["pages"] == M.SELFCHECK_PAGES == 20 and green["page_misses_allowed"] == M.SELFCHECK_PAGE_MISSES == 2, green
    assert green["status"] == "ok" and green["pages_ok"] == green["flips_ok"] == 20 and green["page_miss_kinds"] == {}, \
        f"没改坏的 20 页全认对, 没有认不出的: {green}"
    two = run_sc(M, 2)
    assert two["status"] == "ok" and two["pages_ok"] == 18 and two["page_miss_kinds"] == {"none|plain": 1, "none|rotated": 1}, \
        f"满 20 页认不出 2 页还算过 (12-03 判定那一趟就是 18/20), 按认成什么、转没转过计数: {two}"
    three = run_sc(M, 3)
    assert three["status"] == "failed" and three["pages_ok"] == 17, f"认不出第 3 页就不过: {three}"
    assert len(seen) == n_scored, f"后两遍和第一遍跑的不是同一批图: 多算了 {len(seen) - n_scored} 次"
    noexif = run_sc(noexif_mod)
    assert noexif["status"] == "failed" and noexif["pages"] == 20 and noexif["pages_ok"] <= 10 and \
        set(noexif["page_miss_kinds"]) <= {k for k in noexif["page_miss_kinds"] if k.endswith("|rotated")} and \
        sum(noexif["page_miss_kinds"].values()) >= 10, f"解图不按 EXIF 摆正: 转过的那一半全认不出, 容 2 页也不过: {noexif}"
    _no_leak("自检满 20 页", json.dumps([green, two, three, noexif], ensure_ascii=False))
    return ("满 20 页的自检: 容 2 页认不出、第 3 页不过; 解图不按 EXIF 摆正错一半 (转过的那 10 页) 照样不过; "
            "认不出的页按认成什么、转没转过计数")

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
            "hit=D.XIWU_phase2:30/42,R.TUGE_phase1:0/12;all=D:30/42,R:0/12;prj=TUGE_phase1,XIWU_phase2;cap=60;sha=0123abcd"


def report(step: str, **extra) -> str:
    return json.dumps({"tool": "cover-match", "rev": 1, "step": step, "status": "ok", **extra}, indent=1, ensure_ascii=False) + "\n"


TB_HEAD = 'Traceback (most recent call last):\n  File "x.py", line 9, in run\n    build(row)\n'
CRASHES = {"脚本崩了": "KeyError", "脚本崩了 (说明有好几行)": "ValueError", "脚本崩了 (说明里套了一个 Traceback)": "不明",
           "脚本自己 sys.exit 了一句话": "不明", "脚本崩了 (OpenCV 的 cv2.error)": "cv2.error"}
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
    ("脚本崩了 (OpenCV 的 cv2.error)", {}, 1, "", f"{TB_HEAD}cv2.error: OpenCV(4.14.0) {TEXT_CANARY} (-215:Assertion failed)\n"),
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
    pins = {}
    for ln in lines:
        m = re.fullmatch(r"([A-Za-z0-9_.-]+)==([0-9][0-9A-Za-z.]*)", ln)
        assert m, f"每一行都钉死成 名字==版本 (不 -r 别的文件、不写范围: 解图的库要自己钉): {ln!r}"
        pins[m.group(1).lower()] = m.group(2)
    assert set(pins) == {"pillow", "pillow-heif", "opencv-python-headless", "numpy"}, \
        f"正好四个: Pillow、pillow-heif、opencv-python-headless、numpy: {sorted(pins)}"
    assert int(pins["pillow"].split(".")[0]) >= 13, f"Pillow 要 13 起 (12.x 的 JPEG 缩小解码等有已知的漏洞): {pins['pillow']}"
    lock = LOCK.read_text(encoding="utf-8").lower()
    for name in ("opencv", "numpy", "pillow"):
        assert name not in lock, f"夜跑的 lock 不动 (里面不该有 {name})"
    first = (HERE / "requirements-first-image.txt").read_text(encoding="utf-8")
    assert "opencv" not in first.lower() and "numpy" not in first.lower(), "首图每晚装的那份不动"
    return (f"Pillow=={pins['pillow']}、pillow-heif=={pins['pillow-heif']}、opencv-python-headless=={pins['opencv-python-headless']}、"
            f"numpy=={pins['numpy']} 全钉死; 夜跑的 lock、首图那份都没动")


def sec11(M, c) -> str:
    risks = RISKS.read_text(encoding="utf-8")
    sec = re.search(r"### R-032 .*?(?=\n### R-|\Z)", risks, re.S)
    assert sec, "RISKS.md 里找不到 R-032"
    for first_cell in ("| `SUPABASE_SERVICE_ROLE_KEY`", "| `FEISHU_APP_ID` / `FEISHU_APP_SECRET`"):
        row = next((ln for ln in sec.group(0).splitlines() if ln.startswith(first_cell)), "")
        assert re.search(r"(?<![\w-])cover-match(?![\w-])", row.split("|")[2] if row else ""), \
            f"R-032 矩阵里 {first_cell} 那一行的 TV Actions 格要写 cover-match"
    # 数跟着盘上真用 service_role 的 workflow 走 (cover-match 合进来时是 12 个; 批 4 ⑩b 加了 audience-dryrun)
    n_wf = sum("secrets.SUPABASE_SERVICE_ROLE_KEY" in p.read_text(encoding="utf-8") for p in CI.parent.glob("*.yml"))
    assert n_wf >= 12 and f"TV Actions {n_wf} 个" in sec.group(0) and f"({n_wf} 个 workflow" in sec.group(0), \
        f"R-032 的数要跟着改成 {n_wf} 个 workflow (盘上用 service_role 的 workflow 数)"
    ci = CI.read_text(encoding="utf-8")
    # 编译那一步: D-235 起是 compileall 整个 scripts 目录 (手写清单的老写法也认, 只要两个文件都在)
    comp = next((ln.split() for ln in ci.splitlines() if ln.strip().startswith("run: python -m compileall ")), [])
    compiled = "scripts" in comp or ("scripts/cover_match.py \\" in ci and "scripts/check_cover_match.py \\" in ci)
    assert "check_cover_match.py" in ci and compiled, \
        "ci.yml 的 python job 要跑这个守卫、编译那一步要编译到两个文件 (compileall 整个 scripts 目录)"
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
    return (f"R-032 两行写了 cover-match、轮换写 {n_wf} 个 (= 用 service_role 的 workflow 数); ci.yml 接了守卫和依赖; "
            "docs/36 有「怎么跑」; 文件头写了要紧的几句")


SECTIONS = [(1, sec1), (2, sec2), (3, sec3), (4, sec4), (5, sec5), (6, sec6), (60, sec6b), (7, sec7), (70, sec7b), (71, sec7c), (8, sec8),
            (9, sec9), (90, sec9b), (10, sec10), (11, sec11)]
LABEL = {60: "6", 70: "7", 90: "9"}     # 一节分两部分的, 编号照样写那一节
SLOWEST = (71, 7, 1, 70, 60, 9, 6)        # 多进程跑的时候慢的先派
SLOW = {1, 7, 70}                      # 反证前那一遍不重跑 (§7 第二部分只在对准它的反证里跑)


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
        label = LABEL.get(n, str(n))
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
I37_TAIL_SRC = ('    if any(r in ("ambiguous_missing", "no_page_missing") for r in results):\n        return "missing_att"\n'
                '    if "self_copy" in results:\n        return "self_copy"\n    if "self_copy_phone" in results:\n        return "self_copy_phone"\n')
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
    ("校验码不核", "src", "    if _digest(body) != m.group(8):\n        return None, CALIB_BAD, \"checksum\"\n", "", 1, 5),
    ("门槛不查范围", "src", "            if not (FLOOR <= f <= CAP):\n", "            if False:\n", 1, 5),
    ("合计不核", "src", "        if s != tot[c]:\n            return None, CALIB_BAD, \"inconsistent\"\n", "", 1, 5),
    ("同账号的对子也定门槛", "src", '        clean = [n for n in negs if not n["same_account"]]\n        same = [n for n in negs if n["same_account"]]',
     '        clean = list(negs)\n        same = [n for n in negs if n["same_account"]]', 1, 6),
    ("LNKT 不跳过", "src", '        if pid == LNKT or platform == "douyin":', '        if False:', 1, 6),
    ("calib 抄错了照样往下跑", "src", "        if calib is None:\n            rep.update(", "        if calib is None and False:\n            rep.update(", 1, 6),
    ("I-37 不看校准砍掉的那一类", "src", "        if bad37[\"D\"] or cut37:", "        if bad37[\"D\"]:", 1, 6),
    ("砍掉的项目照样下载", "src", 'None) or calib["cut"].get((pid, p.cls)) or \\\n', 'None) or \\\n', 1, 6),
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
    ("崩了的异常名不看像不像异常", "wf", "*(Error|Exception|Exit|Interrupt|Timeout)|cv2", "*|cv2", 1, 9),
    ("cv2.error 不认", "wf", "|cv2\\.error)(:|$)'", ")(:|$)'", 1, 9),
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
    ("Pillow 又从首图那份拿 (范围 <13)", "req", "Pillow==13.0.0\n", "-r requirements-first-image.txt\n", 1, 10),
    ("Pillow 不钉死", "req", "Pillow==13.0.0\n", "Pillow>=13.0\n", 1, 10),
    ("Pillow 钉回 12.3.0", "req", "Pillow==13.0.0\n", "Pillow==12.3.0\n", 1, 10),
    ("pillow-heif 不钉死", "req", "pillow-heif==1.8.1\n", "pillow-heif>=0.18,<2\n", 1, 10),
    ("文件头不说不传模型的钥匙", "wf", "不传任何模型的钥匙", "不传别的钥匙", 1, 11),
    ("文件头不说什么时候点", "wf", "约 01:00–08:00 UTC", "随时", 1, 11),
    # ── 评审第二轮补的 (11-30) ──
    ("拉开 0.10 不先取整 (0.90 / 0.80 成了拉不开)", "src", "        if round(top[0] - second, 4) < SEP:", "        if top[0] - second < SEP:", 1, 2),
    ("一篇里 self_copy 排在 ambiguous 前面", "src",
     '    if "ambiguous" in rs or "ambiguous_missing" in rs:\n        return "ambiguous"\n    if any(r.startswith("self_copy") for r in results):\n        return "self_copy"\n',
     '    if any(r.startswith("self_copy") for r in results):\n        return "self_copy"\n    if "ambiguous" in rs or "ambiguous_missing" in rs:\n        return "ambiguous"\n',
     1, 2),
    ("离门槛多远不取整", "src", "            m = round(score - t, 4)\n", "            m = score - t\n", 1, 2),
    ("「不是封面」的上界 0.50 → 0.45", "src", "NOT_COVER_UPPER = 0.50 ", "NOT_COVER_UPPER = 0.45 ", 1, 4),
    ("「不是封面」先于「不到 20 篇」", "src",
     '    if decided < DECIDED_MIN:\n        return "cannot_judge", "too_few_decided", info\n    if lo >= FIRST_LOWER:',
     '    if up < NOT_COVER_UPPER:\n        return "not_cover", None, info\n    if decided < DECIDED_MIN:\n'
     '        return "cannot_judge", "too_few_decided", info\n    if lo >= FIRST_LOWER:', 1, 4),
    ("I-37 不是自己的图: 上界 0.20 → 0.30", "src", "    if up < I37_UPPER and share", "    if up < 0.30 and share", 1, 4),
    ("a 那道关单图帖用点估计", "src", "    lo = wilson(single_hits, single_n)[0]\n",
     "    lo = single_hits / single_n if single_n else 0.0\n", 1, 4),
    ("门槛 0.950 读不回", "src", "            if not (FLOOR <= f <= CAP):\n", "            if not (FLOOR <= f < CAP):\n", 1, 5),
    ("校准名单不核", "src", "    if not ({p for p, _c in cut} | {p for _c, p in hits}) <= set(projects):\n", "    if False:\n", 1, 5),
    ("没校准的项目照样判", "src", '    calibrated = set(calib["projects"])\n', "    calibrated = set(projects)\n", 1, 6),
    ("I-37 照样下载笔记截图那一类判不了的", "src", "        i37_plan[pid] = [] if why else posts\n", "        i37_plan[pid] = posts\n", 1, 6),
    ("相关截图比专门截图列优先", "src", "shots=(ded[:MAX_FILES] if ded else rel)", "shots=(rel if rel else ded[:MAX_FILES])", 1, 6),
    ("专门截图列不取前 6 个", "src", "shots=(ded[:MAX_FILES] if ded else rel)", "shots=(ded if ded else rel)", 1, 6),
    ("附件不取前 6 个", "src", "        atts = files[:MAX_FILES]", "        atts = files", 1, 6),
    ("相关截图不取前 6 个", "src", "        rel = _files(cols.get(RELATED))[:MAX_FILES]\n", "        rel = _files(cols.get(RELATED))\n", 1, 6),
    ("校准每类每项目 60 → 100 篇", "src", "MAX_SINGLE = 60 ", "MAX_SINGLE = 100 ", 1, 6),
    ("I-37 每项目 100 → 150 篇", "src", "MAX_I37 = 100 ", "MAX_I37 = 150 ", 1, 6),
    ("校准的 max_posts 能调高", "src", "calibrate(run, min(MAX_SINGLE, cap) if cap else MAX_SINGLE)", "calibrate(run, cap if cap else MAX_SINGLE)", 1, 6),
    ("判定的 max_posts 能调高", "src", "verdict(run, calib, min(MAX_MULTI, cap) if cap else MAX_MULTI, min(MAX_I37, cap) if cap else MAX_I37)",
     "verdict(run, calib, cap if cap else MAX_MULTI, cap if cap else MAX_I37)", 1, 6),
    ("只认 LNKT, 别的抖音帖不跳过", "src", '        if pid == LNKT or platform == "douyin":', "        if pid == LNKT:", 1, 6),
    ("校准不按发布链接去重", "src", "            group = dedup([p for p in run.posts if p.project == pid and p.cls == cls and p.n_files == 1])",
     "            group = sorted([p for p in run.posts if p.project == pid and p.cls == cls and p.n_files == 1], key=lambda p: p.rank)", 1, 6),
    ("I-36 不按发布链接去重", "src", "        posts = dedup([p for p in run.posts if p.project == pid and p.n_files >= 2 and p.cls is not None])",
     "        posts = sorted([p for p in run.posts if p.project == pid and p.n_files >= 2 and p.cls is not None], key=lambda p: p.rank)", 1, 6),
    ("I-37 不按发布链接去重", "src", "        posts = dedup([p for p in run.posts if p.project == pid and p.source == I37_IMAGE and p.i37_shots])[:cap_i37]",
     "        posts = sorted([p for p in run.posts if p.project == pid and p.source == I37_IMAGE and p.i37_shots], key=lambda p: p.rank)[:cap_i37]", 1, 6),
    ("撞了时限不判 incomplete", "src", '        elif r["stopped"] in ("deadline", "aborted"):\n            gate_reason = "incomplete"\n', "", 1, 6),
    ("账号空的也算同一个账号", "src", "            same_acc = bool(a_post.account) and a_post.account == b_post.account",
     "            same_acc = a_post.account == b_post.account", 1, 60),
    ("同正文指纹的照样配", "src", "            if a_post.sha and a_post.sha == b_post.sha:", "            if False:", 1, 60),
    ("正文指纹都空也算一样", "src", "            if a_post.sha and a_post.sha == b_post.sha:", "            if a_post.sha == b_post.sha:", 1, 60),
    ("同一张图的照样配", "src", '.count("1") <= DHASH_SAME_BITS', '.count("1") <= -1', 1, 60),
    ("同发布链接的照样配", "src", "            if a_post.key == b_post.key:", "            if False:", 1, 60),
    ("neg_drift 把同账号的也算上", "src",
     '        clean = [n for n in negs if not n["same_account"]]\n        copied = class_thresholds(calib, c)',
     '        clean = list(negs)\n        copied = class_thresholds(calib, c)', 1, 60),
    ("挨着门槛的那一类照样判", "src", "        if bad:      # 这一类整体判不了", "        if False:    # 这一类整体判不了", 1, 60),
    ("校准不看兜底能不能用", "src", "        orb_ok = orb_usable(clean, thr)\n", "        orb_ok = True\n", 1, 60),
    ("反例不分类", "src", '        negs = [n for r in per.values() for n in r["neg"] if n["cls"] == cls]',
     '        negs = [n for r in per.values() for n in r["neg"]]', 1, 60),
    ("self_copy 算命中", "src", '                hits[(cls, pid)] = (res["first"], compared)', '                hits[(cls, pid)] = (res["first"] + res["self_copy"], compared)', 1, 60),
    ("no_hit_calib 也砍专门截图列", "src", '            if cls == "R" and pid not in I37_PROJECTS and no_hit_calib(',
     "            if pid not in I37_PROJECTS and no_hit_calib(", 1, 60),
    ("判定不看兜底能不能用", "src", '            rs = [classify_shot(s, final[c], calib["orb"][c]) for s in p["shots"]]',
     '            rs = [classify_shot(s, final[c], True) for s in p["shots"]]', 1, 60),
    ("判定都用相关截图那一类的门槛", "src", '            rs = [classify_shot(s, final[c], calib["orb"][c]) for s in p["shots"]]',
     '            rs = [classify_shot(s, final["R"], calib["orb"][c]) for s in p["shots"]]', 1, 60),
    ("判定用抄进来的门槛 (同篇第二名提过的不用)", "src", '            rs = [classify_shot(s, final[c], calib["orb"][c]) for s in p["shots"]]',
     '            rs = [classify_shot(s, class_thresholds(calib, c), calib["orb"][c]) for s in p["shots"]]', 1, 60),
    ("同篇第二名两档都拿大图的分", "src", "                        sc_ = [(rec[tier][0], j) for", '                        sc_ = [(rec["big"][0], j) for', 1, 60),
    ("同篇第二名只看第 1 个附件最高的", "src", "                        if round(top[0] - t, 4) >= SIBLING_ABOVE:\n",
     "                        if round(top[0] - t, 4) >= SIBLING_ABOVE and top[1] == 0:\n", 1, 60),
    ("两档都提过 0.95 也照样判", "src", '            class_bad[c] = "sibling_too_close"\n', "            pass\n", 1, 60),
    ("neg_drift 不挡这一类", "src", '        if drift and class_bad[c] is None:\n            class_bad[c] = "neg_drift"\n', "", 1, 60),
    ("neg_drift 不挡 I-37", "src", '    bad37 = {c: class_reason(calib, c) or ("neg_drift" if out["neg_drift"][c]["bad"] else None) for c in CLASSES}',
     "    bad37 = {c: class_reason(calib, c) for c in CLASSES}", 1, 60),
    ("I-37 把相关截图也算成证据", "src", '                side[aggregate_i37([classify_shot(s, thr_r,', '                k[aggregate_i37([classify_shot(s, thr_r,', 1, 60),
    ("附件解图时的怪错让整趟崩", "src",
     '                    except Exception:  # noqa: BLE001 — 一个怪文件不能让一整趟崩掉 (报错里可能有数据, 只记写死的词)\n'
     '                        with self.lock:\n                            self.dl["att_error"] += 1\n', "", 1, 60),
    ("比的时候的怪错让整趟崩", "src", "rec, failed = (None, True) if a is None else self.pair_checked(shot, a)",
     "rec, failed = (None, True) if a is None else (self.pair(shot, a), False)", 1, 60),
    ("拿不到的附件不算缺了对手", "src", "rec, failed = (None, True) if a is None else self.pair_checked(shot, a)",
     "rec, failed = (None, False) if a is None else self.pair_checked(shot, a)", 1, 60),
    ("比的时候出错不算缺了对手", "src", "            return None, True\n", "            return None, False\n", 1, 60),
    ("缺了对手也算拉开", "src", "        if missing:      #", "        if False:      #", 1, 2),
    ("self_copy 要先拉开 (I-37 里两张差不多的附件算成露出来)", "src", "        if copy:      #", "        if copy and round(top[0] - second, 4) >= SEP:      #", 1, 2),
    # ── 第二次复审补的 (11-30, TV#323): 缺了附件、self_copy 的次序 ──
    ("缺了对手只在大图一档算", "src", "        if missing:      #", '        if missing and via == "big":      #', 1, 2),
    ("缺了对手、拉不开的还记 ambiguous", "src", "        if missing:      #", "        if missing and round(top[0] - second, 4) >= SEP:      #", 1, 2),
    ("判定那一趟判 I-36 时不看缺了的附件", "src", '            rs = [classify_shot(s, final[c], calib["orb"][c]) for s in p["shots"]]',
     '            rs = [classify_shot({**s, "missing": 0}, final[c], calib["orb"][c]) for s in p["shots"]]', 1, 6),
    ("判定那一趟比完不记缺了的附件", "src", '            shots = [run.shot_records(s, got["atts"]) for s in got["shots"]]',
     '            shots = [{**run.shot_records(s, got["atts"]), "missing": 0} for s in got["shots"]]', 1, 6),
    ("判定那一趟早停时不看缺了的附件", "src",
     '            agg = aggregate_post([classify_shot(s, copied[post.cls], calib["orb"][post.cls])[0] for s in shots])',
     '            agg = aggregate_post([classify_shot({**s, "missing": 0}, copied[post.cls], calib["orb"][post.cls])[0] for s in shots])', 1, 6),
    ("I-37 把缺了附件的算成露出来", "src", '    if any(r in ("first", "other", "ambiguous") for r in results):\n        return "exposed"\n',
     '    if any(r in ("first", "other", "ambiguous", "ambiguous_missing") for r in results):\n        return "exposed"\n', 1, 2),
    ("I-37 缺了附件的进分母", "src", '        compared = sum(v for key, v in k.items() if key != "missing_att")',
     "        compared = sum(k.values())", 1, 6),
    ("纹理太少的附件算缺了对手", "src", "            missing += failed\n", "            failed = failed or rec is None\n            missing += failed\n", 1, 60),
    ("self_copy 只认第 1 个附件", "src", "        if copy:      #", "        if copy and top[1] == 0:      #", 1, 2),
    ("self_copy 看任何一个过了门槛的附件", "src", '        copy = is_self_copy(shot["aspect"], top[4], top[3])',
     '        copy = any(is_self_copy(shot["aspect"], c[4], c[3]) for c in passing)', 1, 2),
    ("手机屏比例看截图的宽高比", "src", '"self_copy_phone" if top[4] >= PHONE_RATIO else', '"self_copy_phone" if shot["aspect"] >= PHONE_RATIO else', 1, 2),
    ("缺了附件、拉不开时不先判 self_copy", "src", "        if copy:      #",
     "        if copy and (not missing or round(top[0] - second, 4) >= SEP):      #", 1, 2),
    ("什么格式都解", "src", "im = Image.open(io.BytesIO(data), formats=formats)", "im = Image.open(io.BytesIO(data))", 1, 60),
    ("截图不查形状", "src", "                    if min(w, h) < SHOT_MIN_SIDE or h < w * SHOT_MIN_ASPECT:\n", "                    if False:\n", 1, 60),
    ("长截图不截", "src", "                    if h > w * SHOT_MAX_ASPECT:\n", "                    if False:\n", 1, 60),
    ("生产的截图解法不查形状", "src", "    gray = decode_gray(data, SHOT_LONG, decode, shot=True, meta=meta)",
     "    gray = decode_gray(data, SHOT_LONG, decode, meta=meta)", 1, 60),
    ("自检没过也说过了", "src", '    info["status"] = "ok" if ok else "failed"\n', '    info["status"] = "ok"\n', 1, 70),
    ("自检的翻转不看分数", "src", '        info["flips_ok"] += tier_score(flip, a, "big")[0] < FLOOR\n', '        info["flips_ok"] += 1\n', 1, 70),
    ("自检不满 20 页也容一页", "src", '    misses = SELFCHECK_PAGE_MISSES if info["pages"] >= SELFCHECK_PAGES else 0\n',
     "    misses = SELFCHECK_PAGE_MISSES\n", 1, 70),
    ("满 20 页又只容 1 页 (12-03 判定那一趟 18/20 就会停)", "src", "SELFCHECK_PAGE_MISSES = 2 ", "SELFCHECK_PAGE_MISSES = 1 ", 1, 71),
    ("满 20 页容 3 页", "src", "SELFCHECK_PAGE_MISSES = 2 ", "SELFCHECK_PAGE_MISSES = 3 ", 1, 71),
    ("认不出的页不计数", "src", '            info["page_miss_kinds"][kind] = info["page_miss_kinds"].get(kind, 0) + 1\n',
     "            pass\n", 1, 71),
    ("细搜回到 ±0.5% 三档 (会跨过真宽度)", "src", "    for k in sorted(widths):\n        s = k / work\n",
     "    for k in sorted({max(1, round(clamp(s0 * f) * work)) for _c, s0 in refined[:2] for f in (0.995, 1.0, 1.005)}):\n"
     "        s = k / work\n", 1, 70),
    # ── 第三次 (11-30, TV#323 第二次复审之后): 谁都没过的缺附件帖、超过 6 个附件、I-37 的 missing_att、self_copy 的几种走法 ──
    ("缺了附件、谁都没过门槛也记 no_page", "src", '    return ("no_page_missing" if missing else "no_page"), None', '    return "no_page", None', 1, 2),
    ("缺了附件、谁都没过门槛也记 no_page (整趟: TXQ 那篇进了 I-37 的分母)", "src",
     '    return ("no_page_missing" if missing else "no_page"), None', '    return "no_page", None', 1, 6),
    ("I-37 不把谁都没过的缺附件帖记 missing_att", "src",
     '    if any(r in ("ambiguous_missing", "no_page_missing") for r in results):\n        return "missing_att"\n',
     '    if "ambiguous_missing" in results:\n        return "missing_att"\n', 1, 2),
    ("I-37 不把谁都没过的缺附件帖记 missing_att (整趟: TXQ)", "src",
     '    if any(r in ("ambiguous_missing", "no_page_missing") for r in results):\n        return "missing_att"\n',
     '    if "ambiguous_missing" in results:\n        return "missing_att"\n', 1, 6),
    ("I-36 把谁都没过的缺附件帖当 ambiguous", "src", '    if "ambiguous" in rs or "ambiguous_missing" in rs:\n',
     '    if "ambiguous" in rs or "ambiguous_missing" in rs or "no_page_missing" in rs:\n', 1, 2),
    ("附件超过 6 个不记总数 (第 7、8 个不算缺)", "src", "n_files=len(files)", "n_files=len(atts)", 1, 6),
    ("第 6 个以后的附件不补 None (不算缺)", "src", '            out["atts"] += [None] * max(0, (post.n_files or 0) - len(post.atts))', "            pass", 1, 6),
    ("反例里同一张图那条碰上 None 就崩", "src", "any(x is not None and y is not None and bin(x.dhash ^ y.dhash)", "any(bin(x.dhash ^ y.dhash)", 1, 60),
    ("最高分同分时取次序靠后的附件", "src", "        top = max(passing, key=lambda c: (c[0], -c[1]))", "        top = max(passing, key=lambda c: (c[0], c[1]))", 1, 2),
    ("相关截图的旁证不看缺了的附件", "src", 'side[aggregate_i37([classify_shot(s, thr_r, calib["orb"]["R"])[0] for s in p["R"]])] += 1',
     'side[aggregate_i37([classify_shot({**s, "missing": 0}, thr_r, calib["orb"]["R"])[0] for s in p["R"]])] += 1', 1, 6),
    ("I-37 的相关截图比完不记缺了的附件", "src", '"R": [run.shot_records(s, got["atts"]) for s in rel]',
     '"R": [{**run.shot_records(s, got["atts"]), "missing": 0} for s in rel]', 1, 6),
    ("I-37 的分母忘了 self_copy_phone", "src", '        compared = sum(v for key, v in k.items() if key != "missing_att")',
     '        compared = k["exposed"] + k["self_copy"] + k["no_page"]', 1, 60),
    ("I-37 的分母把 self_copy_phone 也拿掉", "src", '        compared = sum(v for key, v in k.items() if key != "missing_att")',
     '        compared = sum(v for key, v in k.items() if key not in ("missing_att", "self_copy_phone"))', 1, 60),
    ("I-37 的分子把 missing_att 算成露出来", "src", '            v, why, info = i37_verdict(k["exposed"], k["self_copy"], compared)',
     '            v, why, info = i37_verdict(k["exposed"] + k["missing_att"], k["self_copy"], compared)', 1, 60),
    ("I-37 的 self_copy 占比把 missing_att 算进去", "src", '            v, why, info = i37_verdict(k["exposed"], k["self_copy"], compared)',
     '            v, why, info = i37_verdict(k["exposed"], k["self_copy"] + k["missing_att"], compared)', 1, 60),
    ("I-37 撞了时限时分母把 missing_att 算进去", "src", '            v, why, info = "cannot_judge", "incomplete", {"compared": compared}',
     '            v, why, info = "cannot_judge", "incomplete", {"compared": sum(k.values())}', 1, 60),
    ("I-37 self_copy_phone 排在 missing_att 前面", "src", I37_TAIL_SRC,
     '    if "self_copy_phone" in results and "self_copy" not in results:\n        return "self_copy_phone"\n'
     '    if any(r in ("ambiguous_missing", "no_page_missing") for r in results):\n        return "missing_att"\n'
     '    if "self_copy" in results:\n        return "self_copy"\n', 1, 2),
    ("I-37 只有带着 self_copy 的缺附件才先记 missing_att", "src", I37_TAIL_SRC,
     '    if "self_copy" in results and any(r in ("ambiguous_missing", "no_page_missing") for r in results):\n        return "missing_att"\n'
     '    if "self_copy" in results:\n        return "self_copy"\n    if "self_copy_phone" in results:\n        return "self_copy_phone"\n'
     '    if any(r in ("ambiguous_missing", "no_page_missing") for r in results):\n        return "missing_att"\n', 1, 2),
    ("I-37 几张截图都缺附件说不上时算露出来", "src", '    if any(r in ("first", "other", "ambiguous") for r in results):\n        return "exposed"\n',
     '    if any(r in ("first", "other", "ambiguous") for r in results) or (results and all(r == "ambiguous_missing" for r in results) '
     'and len(results) > 1):\n        return "exposed"\n', 1, 2),
    ("缺了附件时不看显示宽 (当成原样)", "src", '        copy = is_self_copy(shot["aspect"], top[4], top[3])',
     '        copy = is_self_copy(shot["aspect"], top[4], 1.0 if missing else top[3])', 1, 2),
    ("缺了附件时第 2 个附件原样的不算 self_copy", "src", "        if copy:      #", "        if copy and (not missing or top[1] == 0):      #", 1, 2),
    ("缺了附件时手机屏比例原样的不算 self_copy", "src", "        if copy:      #", "        if copy and (not missing or top[4] < PHONE_RATIO):      #", 1, 2),
    ("缺了附件时兜底认出来的原样不算 self_copy", "src", "        if copy:      #", '        if copy and (not missing or via != "orb"):      #', 1, 2),
    ("只有大图一档认 self_copy", "src", "        if copy:      #", '        if copy and via == "big":      #', 1, 2),
    # ── 第四次 (11-30, TV#323 第四次复审): 校准里唯一那一对比的时候出错的单图帖、7 个 / 8 个附件、附件全是纹理太少的、旁证、同分 ──
    ("校准时唯一那一对比的时候出错的单图帖也算比过 (SYNE 凑满 35 篇被砍)", "src",
     'if all(r is None for s in shot_recs for r in s["atts"]):      # 每一对都比的时候出错', "if False:      # 每一对都比的时候出错", 1, 6),
    ("第 7 个以后才补 None (少补一个)", "src", "max(0, (post.n_files or 0) - len(post.atts))", "max(0, (post.n_files or 0) - len(post.atts) - 1)", 1, 60),
    ("附件超过 7 个才补 None", "src", '            out["atts"] += [None] * max(0, (post.n_files or 0) - len(post.atts))',
     '            if (post.n_files or 0) > MAX_FILES + 1:\n                out["atts"] += [None] * max(0, (post.n_files or 0) - len(post.atts))', 1, 60),
    ("I-37 的笔记截图只比前 6 个附件 (补的 None 不算缺)", "src", '            d = [run.shot_records(s, got["atts"]) for s in got["shots"]]',
     '            d = [run.shot_records(s, got["atts"][:len(post.atts)]) for s in got["shots"]]', 1, 6),
    ("I-37 的相关截图只比前 6 个附件 (补的 None 不算缺)", "src", '"R": [run.shot_records(s, got["atts"]) for s in rel]',
     '"R": [run.shot_records(s, got["atts"][:len(post.atts)]) for s in rel]', 1, 6),
    ("内容配图的帖第 6 个以后不补 None", "src", '            out["atts"] += [None] * max(0, (post.n_files or 0) - len(post.atts))',
     '            out["atts"] += [None] * (0 if post.source == I37_IMAGE else max(0, (post.n_files or 0) - len(post.atts)))', 1, 6),
    ("I-36 附件全是纹理太少的也算比过", "src",
     '            if all(r is None for s in shots for r in s["atts"]):\n                res["status"]["low_texture"] += 1\n',
     '            if False:\n                res["status"]["low_texture"] += 1\n', 1, 6),
    ("I-37 附件全是纹理太少的也算比过", "src", '            if all(r is None for s in d for r in s["atts"]):\n', "            if False:\n", 1, 6),
    ("旁证用笔记截图那一类的门槛", "src", 'side[aggregate_i37([classify_shot(s, thr_r, calib["orb"]["R"])[0] for s in p["R"]])] += 1',
     'side[aggregate_i37([classify_shot(s, thr_d, calib["orb"]["R"])[0] for s in p["R"]])] += 1', 1, 60),
    ("旁证用笔记截图那一类的兜底设置", "src", 'side[aggregate_i37([classify_shot(s, thr_r, calib["orb"]["R"])[0] for s in p["R"]])] += 1',
     'side[aggregate_i37([classify_shot(s, thr_r, calib["orb"]["D"])[0] for s in p["R"]])] += 1', 1, 60),
    ("旁证把笔记截图也算进去", "src", 'side[aggregate_i37([classify_shot(s, thr_r, calib["orb"]["R"])[0] for s in p["R"]])] += 1',
     'side[aggregate_i37([classify_shot(s, thr_r, calib["orb"]["R"])[0] for s in p["D"] + p["R"]])] += 1', 1, 60),
    ("缺了附件时同分取次序靠后的附件", "src", "        top = max(passing, key=lambda c: (c[0], -c[1]))",
     "        top = max(passing, key=lambda c: (c[0], c[1] if missing else -c[1]))", 1, 2),
    ("小图一档同分取次序靠后的附件", "src", "        top = max(passing, key=lambda c: (c[0], -c[1]))",
     '        top = max(passing, key=lambda c: (c[0], c[1] if via == "thumb" else -c[1]))', 1, 2),
    ("兜底那一档同分取次序靠后的附件", "src", "        top = max(passing, key=lambda c: (c[0], -c[1]))",
     '        top = max(passing, key=lambda c: (c[0], c[1] if via == "orb" else -c[1]))', 1, 2),
    ("校准时只要有一对比的时候出错就整篇当没比 (SYNH 两张截图那篇)", "src",
     '                if all(r is None for s in shot_recs for r in s["atts"]):',
     '                if any(r is None for s in shot_recs for r in s["atts"]):', 1, 6),
    ("校准的 posts 把 low_texture 又数一遍", "src", 'entry = {"posts": sum(v for k, v in st.items() if k != "low_texture"), "compared": compared,',
     'entry = {"posts": sum(st.values()), "compared": compared,', 1, 6),
    ("缺了附件时第 2 个以后的手机屏比例原样不算 self_copy", "src", "        if copy:      #",
     "        if copy and not (missing and top[1] > 0 and top[4] >= PHONE_RATIO):      #", 1, 2),
    # Codex 在 TV#323 (c4fa5b6) 提的两条
    ("反例过没过门槛不看兜底", "src", "    return orb_ok and neg_orb_over(neg, thr)\n", "    return False\n", 1, 3),
    ("判定那一趟的 neg_drift 不传兜底开关 (兜底过门槛的反例不算)", "src", "        over = sum(1 for n in clean if neg_over(n, copied, orb_c))",
     "        over = sum(1 for n in clean if neg_over(n, copied))", 1, 60),
    ("判定那一趟的 neg_drift 不管这一类的兜底开关、一律算兜底", "src", '        orb_c = calib["orb"][c]', "        orb_c = True", 1, 60),
    ("判定那一趟同账号那一数不传兜底开关", "src", 'n["same_account"] and neg_over(n, copied, orb_c))}', 'n["same_account"] and neg_over(n, copied))}', 1, 60),
    ("校准的同账号那一数不传兜底开关", "src", '        info["same_account"]["over"] = sum(1 for n in same if neg_over(n, thr, orb_ok))',
     '        info["same_account"]["over"] = sum(1 for n in same if neg_over(n, thr))', 1, 60),
    ("截图的宽高比用截下来那一段的 (decode_shot 不给)", "src", '    return Shot(gray, aspect=meta["aspect"])', "    return Shot(gray)", 1, 60),
    ("截之前的宽高比记成截下来那一段的", "src", 'meta["aspect"] = h / w      #', 'meta["aspect"] = min(h, int(w * SHOT_MAX_ASPECT)) / w      #', 1, 60),
    ("生产的截图解法不走 decode_shot (宽高比用截下来那一段的)", "src", "(lambda b, f: decode_shot(b, FI.decode_as(f)))",
     "(lambda b, f: Shot(decode_gray(b, SHOT_LONG, FI.decode_as(f), shot=True)))", 1, 60),
    # TV#323 第五次复审 (看的是 a24c44c) 补的
    ("反例的兜底分数又只留分数最高的一条 (不分档)", "src", '"orb": orb_per_tier(orbs)})', '"orb": max(orbs, key=lambda o: o[0]) if orbs else None})', 1, 60),
    ("反例的兜底分数每一档留先碰上的那条 (不是最高的)", "src", "        if o[1] not in best or o[0] > best[o[1]][0]:", "        if o[1] not in best:", 1, 3),
    ("截之前的宽高比在按 EXIF 摆正之前量", "src",
     '                im = ImageOps.exif_transpose(im)\n                w, h = im.size\n                if meta is not None:\n'
     '                    meta["aspect"] = h / w',
     '                w, h = im.size\n                if meta is not None:\n                    meta["aspect"] = h / w\n'
     '                im = ImageOps.exif_transpose(im)\n                w, h = im.size', 1, 60),
    ("校准每个项目自己那一组不管兜底开关、一律算兜底", "src", '"neg_over": sum(1 for n in own if neg_over(n, thr, orb_ok))',
     '"neg_over": sum(1 for n in own if neg_over(n, thr, True))', 1, 60),
    ("判定那一趟的 neg_drift 按同篇第二名提过的门槛数", "src", "        over = sum(1 for n in clean if neg_over(n, copied, orb_c))",
     "        over = sum(1 for n in clean if neg_over(n, final[c], orb_c))", 1, 60),
]


def _break_one(job: tuple) -> str:
    """改坏一处, 只跑对准它的那一节。回一行: ✓ 红了 / ❌ 没红。"""
    i, raw, req, src = job
    what, target, old, new, n, want = MUTATIONS[i]
    text = {"wf": raw, "req": req, "src": src}[target]
    got_n = text.count(old)
    if got_n != n:
        return f"  ❌ 反证「{what}」的原文在 {target} 里出现 {got_n} 次, 要 {n} 次: 原文改了就把反证一起改"
    mut = text.replace(old, new)
    label = LABEL.get(want, str(want))
    try:
        M = _load(mut, f"m{i}") if target == "src" else None
    except Exception as e:  # noqa: BLE001 — 改坏了载不进来也算红 (但要红在该红的那一节: 这里不算)
        return f"  ❌ 反证「{what}」改完载不进来: {type(e).__name__}"
    fails, _ = check(mut if target == "wf" else raw, mut if target == "req" else req, mut if target == "src" else src,
                     M=M, only={want})
    if any(f.startswith(f"§{label} ") for f in fails):
        return f"  ✓ 反证红了: {what} (§{label})"
    return f"  ❌ 反证没红: {what} (要 §{label}, 实际 {fails or '全过'})"


def _one_section(job: tuple) -> tuple[list[str], list[str]]:
    n, raw, req, src = job
    return check(raw, req, src, only={n})


def spread(fn, jobs: list, slow_first) -> list:
    """分到几个进程里跑 (各节、各条反证互不相干), 慢的先派; 结果照原来的次序回。子进程死了、抛了异常会原样抛出来 (红)。
    开不了 fork 的系统上一条一条跑。"""
    if "fork" not in multiprocessing.get_all_start_methods():
        return [fn(j) for j in jobs]
    order = sorted(range(len(jobs)), key=lambda i: slow_first(jobs[i]))
    with ProcessPoolExecutor(os.cpu_count() or 1, mp_context=multiprocessing.get_context("fork")) as ex:
        futs = {i: ex.submit(fn, jobs[i]) for i in order}
        return [futs[i].result() for i in range(len(jobs))]


def sections(raw: str, req: str, src: str, only) -> tuple[list[str], list[str]]:
    """和 check 一样, 只是每一节各在一个进程里跑。"""
    fails, oks = [], []
    for f, o in spread(_one_section, [(n, raw, req, src) for n, _f in SECTIONS if n in only], lambda j: SLOWEST.index(j[0]) if
                       j[0] in SLOWEST else len(SLOWEST)):
        fails += f
        oks += o
    return fails, oks


def selftest(raw: str, req: str, src: str, checked: bool = False) -> int:
    """checked: 各节刚在 main 里跑过、都过了, 不再跑一遍。"""
    base = [] if checked else sections(raw, req, src, {n for n, _f in SECTIONS} - SLOW)[0]
    if base:
        print("❌ selftest: 本仓本身就不过, 先修本仓:\n  " + "\n  ".join(base))
        return 1
    lines = spread(_break_one, [(i, raw, req, src) for i in range(len(MUTATIONS))],
                   lambda j: SLOWEST.index(MUTATIONS[j[0]][5]) if MUTATIONS[j[0]][5] in SLOWEST else len(SLOWEST))
    print("\n".join(lines))
    bad = sum(not line.startswith("  ✓") for line in lines)
    if bad or len(lines) != len(MUTATIONS):
        print(f"❌ selftest: {bad} 条反证没红")
        return 1
    print(f"✅ cover-match selftest: {len(MUTATIONS)} 条反证都红了")
    return 0


def main(argv: list[str]) -> int:
    raw = WF.read_text(encoding="utf-8")
    req = REQ.read_text(encoding="utf-8")
    src = SCRIPT.read_text(encoding="utf-8")
    checked = "--selftest" not in argv
    if checked:
        fails, oks = sections(raw, req, src, {n for n, _f in SECTIONS})
        for line in oks:
            print(f"  {line} ✓")
        for f in fails:
            print(f"  ❌ {f}")
        if fails:
            print(f"❌ check_cover_match: {len(fails)} 节不过")
            return 1
        print(f"check_cover_match: {len(SECTIONS)} 节全过")
    return selftest(raw, req, src, checked)   # 反证每次都跑 (CI 只调一行)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
