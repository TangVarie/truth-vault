#!/usr/bin/env python3
"""cover_match.py —— 多图帖的封面、RIO / TXQ / WTG 哪一列: 拿截图和帖子图片那一列的每个附件比像素 (I-36、I-37, D-187;
做法全文: docs/36-cover-match.md 第 3 节, 怎么跑: 第 10 节)。

不调模型 (这个文件里没有调模型的代码, workflow 也不传模型的钥匙)、不写库、0 元。图片只在内存里: 不写盘、不进日志。

两趟 (--step):
  calibrate  只比单图帖 (那张图按定义就是封面, 量命中率) 和「不该对上」的对子 (同一个项目里 A 帖的截图配 B 帖的附件);
             定每类 (专门截图列 D / 相关截图 R) 每档 (大图 big / 小缩略图 thumb) 的门槛; 末尾出「校准结果」一行 (带校验码,
             也记着这一趟校准了哪些项目、每类每项目最多比了几篇)。
  verdict    只认 --calib 传进来的那一行 (工程从校准那一趟的 Summary 原样抄): 没有、格式不对、校验码对不上、门槛不在
             0.80–0.95 之间, 就什么都不下载、什么都不判, 报 calib_missing / calib_bad, 退出码 0。只判那一行里校准过的项目,
             别的判 not_calibrated、不下载。
             I-36: 每个项目的多图帖比到判出来 60 篇 / 抽满 150 篇 / 头 30 篇一篇没对上就停, 再按项目下结论。
             I-37: RIO / TXQ / WTG 两列都有的帖 (每个项目最多 100 篇), 笔记截图比内容配图。
  LNKT_phase1 (抖音) 两趟都跳过 (skipped_douyin)。每一趟开头先自检 (真附件贴进合成的手机页面), 过不了什么都不判。

比法 (docs/36 第 3 节第 2 条): 灰度减去高斯模糊 (sigma = 截图工作宽度 / 64; 附件按显示尺度缩好后用同一个 sigma, 两边在截图的
像素里是同一个滤波), 附件取 3:4–4:3 显示框中间 70%, 多尺度归一化互相关 (numpy FFT)。大图一档: 显示宽度占截图宽度 22%–115%,
128 宽上粗搜 (每级 ×1.03, 前 3 个尺度再在 ±2% 里每 0.5% 试一次), 最好的 2 个到 256 宽上细搜 (±1% 里每个整数像素宽都试);
小缩略图一档: 10%–26%, 256 宽粗搜 (每级 ×1.04)、512 宽细搜。粗搜每级 ×1.06 在合成图上不够: 尺度差 1%, 带通相关系数就从 0.97
掉到 0.6 上下; 细搜只试 ±0.5% 三档会跨过真宽度, 一张图原样缩放对它自己只有 0.76 (docs/36 第 10 节)。
兜底 ORB + RANSAC (种子写死, 转角 > 5° 不要), 求出的位置上再算同一个带通相关系数, 门槛共用。

读库: 只发 GET (PostgREST select), 只读 truth_vault.v_note_first_image_source 和 truth_vault.notes 的几列 (note_id、project_id、
account_id、platform、publish_url、content_sha 和 raw_extra 里的 7 个附件键)。下载走首图步骤的 feishu_media.download (48 MiB 上限、
流式读), 全局每秒最多 3 个请求, 飞书回 429 / 5xx 就退避。

输出: 标准输出只有一份 JSON (全 ASCII): 计数、分数的分位数、门槛、项目代号、写死的状态词; 没有 note_id、文件名、file_token、
链接、account_id、正文。标准错误不进日志 (workflow 不打它)。
退出码: 0 跑完 (含 calib_missing / calib_bad 和「判不了」); 2 参数不对; 3 读库失败或缺 secret; 4 飞书开头就拒 (凭证 / 权限);
5 自检没过。一个文件解图或比的时候出了异常 (形状怪、OpenCV 报错、内存不够) 只记写死的词 (att_error / shot_error / pair_error),
那一个不算, 不让整趟崩掉; 截图太细、太扁、太小记 shot_bad_shape; 只认 JPEG / PNG / WEBP / GIF (heic 那条路加 HEIF)。

用法 (workflow 是 .github/workflows/cover-match.yml, 守卫 scripts/check_cover_match.py):
    cd scripts && python cover_match.py --step calibrate [--projects A,B] [--max-posts N]
    python cover_match.py --step verdict --calib='cm1;...'
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import logging
import math
import os
import re
import sys
import threading
import time
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Optional

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import first_image as FI  # noqa: E402  (解图的上限、HEIC 认法和首图步骤同一套)

# ════════════════════════════════════════════════════════════════════
# 写死的数 (D-187 / docs/36 第 3、4 节; 工程定的, owner 可以否决)
# ════════════════════════════════════════════════════════════════════
FLOOR = 0.80                 # 门槛下限
NEG_MARGIN = 0.05            # 门槛 = max(FLOOR, 「不该对上」第二高分 + 0.05)
CAP = 0.95                   # 算出来高过它, 这一类这一档判不了 (threshold_too_high)
MIN_NEG_PAIRS = 300          # 「不该对上」不到这么多对, 用最高分 + 0.05
SEP = 0.10                   # 最高分要比第二高的高出这么多, 不然 ambiguous
PROJECT_NEG_MAX = 1          # 每个项目自己那一组过门槛的不超过 1 对、也不超过 2%
PROJECT_NEG_SHARE = 0.02
BAND_BELOW, BAND_ABOVE, BAND_SHARE = 0.10, 0.05, 0.10   # 「应该对上」落在门槛下 0.10 到门槛上 0.05 之间的超过一成 → 判不了
NO_HIT_UPPER = 0.10          # 相关截图单图帖命中率 Wilson 上界 < 0.10 → 校准就判不了 (no_hit_calib)
NO_HIT_FIRST = 30            # 判定那一趟: 头 30 篇一篇都没对上任何附件 → 停 (no_hit_30)
DECIDED_MIN = 20             # 判出来 ≥ 20 篇
FIRST_LOWER = 0.80           # first 占判出来的比例 Wilson 下界 ≥ 0.80 → 第一个附件就是封面
NOT_COVER_UPPER = 0.50       # 上界 < 0.50 → 先传的多半不是封面
ATTACH_RATIO = 0.7           # a: 多图帖对上比例的上界 < 0.7 × 单图帖命中率的下界 → cover_not_in_attachments
POOL_MIN_SINGLE = 20         # 这个项目单图帖不到 20 篇, a 用同一类各项目合起来的
SIBLING_ABOVE = 0.10         # b: 最高分比门槛高 0.10 以上的截图, 记同一篇别的附件里的最高分
SIBLING_SHARE = 0.02         #    过门槛的超过 2% → 门槛提到 max(门槛, 99 分位 + 0.05), 提过 0.95 → sibling_too_close
SIBLING_PCT = 0.99
STOP_DECIDED = 60            # 判出来满 60 篇就停
MAX_MULTI = 150              # 多图帖每个项目最多抽 150 篇
MAX_SINGLE = 60              # 单图帖每类每个项目最多 60 篇
MAX_I37 = 100                # I-37 每个项目最多 100 篇
NEG_DRIFT_MAX, NEG_DRIFT_SHARE = 1, 0.01   # 判定那一趟自己配的反例过门槛的超过 1 对、也超过 1% → neg_drift
I37_MIN, I37_LOWER, I37_UPPER, I37_SELF_SHARE = 30, 0.50, 0.20, 0.20
SELF_COPY_SCALE, SELF_COPY_ASPECT, PHONE_RATIO = 0.95, 0.05, 1.9
DHASH_SAME_BITS = 20         # 16×16 差分哈希相差 ≤ 20 位 = 同一张图被两篇用了
MAX_FILES = 6                # 附件、相关截图都最多前 6 个 (附件第 6 个以后的不比, 算缺了对手)
NEG_PARTNERS = {"D": 3, "R": 1}   # 校准: A 帖的截图配前面几篇刚下载的 (专门截图列一篇一张, 多配几篇才凑得够对数)
Z = 1.96
SEED = "cover-match-1"

LNKT = "LNKT_phase1"                                  # 抖音, 这次不判
I37_PROJECTS = ("RIO_phase1", "TXQ_phase1", "WTG_phase1")
IMAGE_COLUMNS = FI.IMAGE_COLUMNS                      # 内容配图 > 笔记配图 > 图片 (v_note_first_image_source 同一条规则)
I37_IMAGE = "内容配图"
DEDICATED = ("笔记截图", "发布截图", "发布截图（含评论）")
RELATED = "相关截图"
CLASSES = ("D", "R")                                  # D = 专门截图列, R = 相关截图
TIER_NAMES = ("big", "thumb")
PROJECT_RE = re.compile(r"[A-Za-z0-9_]{1,40}")
MAX_INPUT_BYTES = FI.MAX_INPUT_BYTES                  # 48 MiB

# 比法的参数
INNER = 0.70
FRAME_MIN, FRAME_MAX = 3 / 4, 4 / 3
BLUR_DIV = 64
PATCH_STD_MIN = 0.5          # 截图上纹理平的地方 (带通后标准差 < 0.5) 不算相关系数, 免得放大噪声
LOW_TEXTURE_STD = 2.0        # 附件中间那块带通后的标准差 (256 宽) 低于它 → low_texture, 不比 (合成照片 13–20, 平涂渐变 0.3)
TIERS = {"big": {"work": 256, "coarse": 128, "lo": 0.22, "hi": 1.15, "step": 1.03},
         "thumb": {"work": 512, "coarse": 256, "lo": 0.10, "hi": 0.26, "step": 1.04}}
TOP_SCALES = 3
REFINE = tuple(1 + 0.005 * k for k in range(-4, 5))
FINE_SPAN = 0.01             # 细搜: 粗的那一层最好的 2 个尺度 ±1% 里, 工作宽度上每个整数像素宽都试 (只试 ±0.5% 的三档会跨过真宽度)
SHOT_LONG, ATT_LONG = 2048, 1024
SHOT_MIN_SIDE, SHOT_MIN_ASPECT, SHOT_MAX_ASPECT = 32, 0.25, 4.0   # 截图的形状 (decode_gray 的 shot)
FORMATS = ("JPEG", "PNG", "WEBP", "GIF")             # 只认这几种 (JPEG 含 MPO); heic 那条路再加 HEIF
ORB_FEATURES, ORB_RATIO, ORB_MIN, ORB_MAX_ANGLE, ORB_SEED = 1500, 0.75, 8, 5.0, 187
SELFCHECK_PAGES, SELFCHECK_COPIES, SELFCHECK_CANDIDATES = 20, 5, 40
SELFCHECK_PAGE_MISSES = 2      # 满 20 页时容 2 页认不出 (12-03: 判定那一趟的真图里有 2 页纹理怪的; 解图不按 EXIF 摆正错的是转过的那一半)

RATE_PER_S = 3.0
DEFAULT_WORKERS = 4
DEFAULT_MAX_MINUTES = 100
HEAD_REFUSALS = 6            # 开头连着这么多次下载都被拒 (凭证 / 权限), 当成不是哪一篇的问题、停

# 状态词 (只有这些进报告)
CALIB_MISSING, CALIB_BAD = "calib_missing", "calib_bad"
REASONS = ("threshold_too_high", "no_negatives", "pos_near_threshold", "no_hit_calib", "project_neg_over", "no_hit_30",
           "cover_not_in_attachments", "sibling_too_close", "neg_drift", "too_few_decided", "in_between", "incomplete",
           "no_posts", "too_few", "self_copy_mostly", "not_calibrated")


class CoverError(Exception):
    def __init__(self, status: str):
        super().__init__(status)
        self.status = status


# ════════════════════════════════════════════════════════════════════
# 解图 (只在内存里)
# ════════════════════════════════════════════════════════════════════
_DECODE_LOCK = threading.Lock()      # 一次只解一张: 几个线程同时解 1 亿像素的图会把 runner 的内存吃光


def decode_gray(data: bytes, long_side: int, decode: str = "auto", *, shot: bool = False,
                meta: Optional[dict] = None) -> np.ndarray:
    """解开、按 EXIF 摆正、透明的垫白、转灰度、长边缩到 ≤ long_side。和首图步骤 (first_image.shrink) 同一套; 出错只抛状态词。
    只认 JPEG / PNG / WEBP / GIF (heic 那条路再加 HEIF): 声明的类型不算数, Pillow 别的解码器 (BMP、TIFF、MSP、XBM……) 一概不碰。
    shot (截图): 短边不到 32 像素、比 4:1 还扁的条 → bad_shape; 比 1:4 还长的长截图只留最上面 4 倍宽那一段 (封面在最上面;
    不截的话后面三层金字塔和 ORB 跟着高度涨, 一张 2×2048 的条就要好几 GB)。
    meta (给了的话): 填 aspect = 摆正之后、截之前的高 / 宽 (self_copy 比的是整张截图的形状, 不是截下来比的那一段; decode_shot 用)。"""
    import warnings

    from PIL import Image, ImageOps

    formats = FORMATS
    if decode == "heic":
        import pillow_heif
        pillow_heif.register_heif_opener()
        formats = FORMATS + ("HEIF",)
    with _DECODE_LOCK:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                Image.MAX_IMAGE_PIXELS = None
                Image.init()          # formats= 只在已经登记的解码器里挑; WEBP 不在 Pillow 默认先载的那几个里
                im = Image.open(io.BytesIO(data), formats=formats)
                w, h = im.size
                if w * h > FI.PIXEL_CAP:
                    raise CoverError("too_many_pixels")
                im.draft("RGB", (long_side * 2, long_side * 2))
                im = ImageOps.exif_transpose(im)
                w, h = im.size
                if meta is not None:
                    meta["aspect"] = h / w      # 截之前: 128×640 的图原样放进截图列, 截完是 4、它自己是 5, 拿截完的比就认不成 self_copy
                if shot:
                    if min(w, h) < SHOT_MIN_SIDE or h < w * SHOT_MIN_ASPECT:
                        raise CoverError("bad_shape")
                    if h > w * SHOT_MAX_ASPECT:
                        im = im.crop((0, 0, w, int(w * SHOT_MAX_ASPECT)))
                if im.mode in ("RGBA", "LA", "P", "PA"):
                    im = im.convert("RGBA")
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    bg.paste(im, mask=im.split()[-1])
                    im = bg
                im = im.convert("L")
                if max(im.size) > long_side:
                    im.thumbnail((long_side, long_side), Image.LANCZOS)
                return np.asarray(im, dtype=np.float32)
        except CoverError:
            raise
        except Exception:  # noqa: BLE001 — 解图库的报错里可能带文件信息, 只留状态词
            raise CoverError("decode_failed") from None


# ════════════════════════════════════════════════════════════════════
# 比法: 带通的多尺度归一化互相关 (+ ORB 兜底)
# ════════════════════════════════════════════════════════════════════
def _cv2():
    import cv2
    cv2.setNumThreads(1)      # 并行靠外面的线程; OpenCV 自己再开线程只会互相抢
    return cv2


def scale_grid(lo: float, hi: float, step: float) -> list[float]:
    n = max(1, math.ceil(math.log(hi / lo) / math.log(step)))
    return [lo * (hi / lo) ** (i / n) for i in range(n + 1)]


def _fast_len(n: int) -> int:
    m = n
    while True:
        k = m
        for p in (2, 3, 5):
            while k % p == 0:
                k //= p
        if k == 1:
            return m
        m += 1


def bandpass(a: np.ndarray, width: int) -> np.ndarray:
    cv2 = _cv2()
    a = a.astype(np.float32, copy=False)
    blur = cv2.GaussianBlur(a, (0, 0), sigmaX=width / BLUR_DIV, borderType=cv2.BORDER_REFLECT)
    return (a - blur).astype(np.float64)


def _resize(a: np.ndarray, w: int, h: int) -> np.ndarray:
    cv2 = _cv2()
    inter = cv2.INTER_AREA if w < a.shape[1] else cv2.INTER_LINEAR
    return cv2.resize(a, (w, h), interpolation=inter)


class Level:
    """截图在一个工作宽度上: 带通图、它的 FFT、两张积分图 (算每个窗口的方差)。"""

    def __init__(self, gray: np.ndarray, width: int):
        h = max(1, round(gray.shape[0] * width / gray.shape[1]))
        self.img = bandpass(_resize(gray, width, h), width)
        self.width = width
        H, W = self.img.shape
        self.fshape = (_fast_len(H), _fast_len(W))
        self.F = np.fft.rfft2(self.img, s=self.fshape)
        self.ii1 = np.zeros((H + 1, W + 1))
        self.ii1[1:, 1:] = self.img.cumsum(0).cumsum(1)
        self.ii2 = np.zeros((H + 1, W + 1))
        self.ii2[1:, 1:] = (self.img ** 2).cumsum(0).cumsum(1)


class Shot:
    """一张截图 (比的是 gray: 长截图已经截成最上面那一段)。aspect 是 self_copy 比的形状: 给了就用给的 (decode_shot 给截之前
    整张截图的), 没给就是 gray 的高 / 宽。"""

    def __init__(self, gray: np.ndarray, aspect: Optional[float] = None):
        self.gray = gray
        self.h, self.w = gray.shape
        self.aspect = self.h / self.w if aspect is None else aspect
        self.levels = {w: Level(gray, w) for w in (128, 256, 512)}
        self._orb = None

    def orb(self):
        if self._orb is None:
            self._orb = _orb_feats(self.gray, 512)
        return self._orb


class Att:
    """一个附件: 显示框 (居中 3:4–4:3)、纹理够不够、16×16 差分哈希、各尺度的模板 (缓存)。"""

    def __init__(self, gray: np.ndarray):
        h, w = gray.shape
        self.h, self.w = h, w
        self.aspect = h / w
        if self.aspect > FRAME_MAX:
            fw, fh = w, w * FRAME_MAX
        elif self.aspect < FRAME_MIN:
            fw, fh = h / FRAME_MIN, h
        else:
            fw, fh = w, h
        x0, y0 = int(round((w - fw) / 2)), int(round((h - fh) / 2))
        self.frame = gray[y0:y0 + int(round(fh)), x0:x0 + int(round(fw))]
        self.fw = self.frame.shape[1]
        self._cache: dict = {}
        t, _n = self.template(256, 1.0)
        self.texture = float(t.std()) if t is not None else 0.0
        self.low = self.texture < LOW_TEXTURE_STD
        self.dhash = dhash(gray)
        self._orb = None

    def implied(self, s: float) -> float:
        """显示框宽 s (占截图宽) → 整个附件显示出来的宽占截图宽多少 (self_copy 看这个)。"""
        return s * self.w / self.fw

    def template(self, width: int, s: float):
        key = (width, round(s, 5))
        got = self._cache.get(key)
        if got is not None:
            return got
        fw = max(1, round(s * width))
        fh = max(1, round(fw * self.frame.shape[0] / self.frame.shape[1]))
        tw, th = round(fw * INNER), round(fh * INNER)
        if tw < 8 or th < 8:
            got = (None, 0.0)
        else:
            bp = bandpass(_resize(self.frame, fw, fh), width)
            x0, y0 = round((fw - tw) / 2), round((fh - th) / 2)
            t = bp[y0:y0 + th, x0:x0 + tw]
            t = t - t.mean()
            got = (t, float(np.sqrt((t * t).sum())))
        if len(self._cache) > 400:
            self._cache.clear()
        self._cache[key] = got
        return got

    def orb(self):
        if self._orb is None:
            self._orb = _orb_feats(self.frame, min(512, self.frame.shape[1]))
        return self._orb


def decode_shot(data: bytes, decode: str = "auto") -> Shot:
    """截图的解图路 (生产的 prepare_shot 和自检都走这条): decode_gray(shot=True) 截好的那一段拿来比, 宽高比用截之前整张的。"""
    meta: dict = {}
    gray = decode_gray(data, SHOT_LONG, decode, shot=True, meta=meta)
    return Shot(gray, aspect=meta["aspect"])


def dhash(gray: np.ndarray) -> int:
    small = _resize(gray, 17, 16)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def ncc_best(lv: Level, t: Optional[np.ndarray], tn: float) -> tuple[float, tuple[int, int]]:
    """模板在截图上每个位置的相关系数 (FFT), 回最大值和位置。模板放不下、平的模板回 -1。"""
    if t is None or tn <= 1e-9:
        return -1.0, (0, 0)
    h, w = t.shape
    H, W = lv.img.shape
    if h > H or w > W:
        return -1.0, (0, 0)
    corr = np.fft.irfft2(lv.F * np.conj(np.fft.rfft2(t, s=lv.fshape)), s=lv.fshape)[:H - h + 1, :W - w + 1]
    ii1, ii2 = lv.ii1, lv.ii2
    s1 = ii1[h:, w:] - ii1[:-h, w:] - ii1[h:, :-w] + ii1[:-h, :-w]
    s2 = ii2[h:, w:] - ii2[:-h, w:] - ii2[h:, :-w] + ii2[:-h, :-w]
    n = h * w
    var = s2 - s1 * s1 / n
    ok = var > n * PATCH_STD_MIN ** 2
    ncc = np.where(ok, corr / (np.sqrt(np.where(ok, var, 1.0)) * tn), 0.0)
    i = int(np.argmax(ncc))
    y, x = divmod(i, ncc.shape[1])
    return float(ncc[y, x]), (y, x)


def tier_score(shot: Shot, att: Att, tier: str) -> tuple[float, float]:
    """一档: 粗搜所有尺度; 前 3 个尺度在粗的那一层上 ±2% 每 0.5% 再试, 留最好的 2 个, 到工作宽度上细搜: ±1% 里每个整数像素宽
    (模板宽) 都试一次。回 (最高相关系数, 那个尺度)。尺度差 1% 带通相关系数就掉一截; 模板宽差 1 个像素 (256 宽上约 0.4%) 也能从
    0.99 掉到 0.8 以下, 所以工作宽度上不按比例跳, 按像素一个个试。"""
    p = TIERS[tier]
    lvc = shot.levels[p["coarse"]]
    coarse = [(ncc_best(lvc, *att.template(p["coarse"], s))[0], s) for s in scale_grid(p["lo"], p["hi"], p["step"])]
    coarse.sort(key=lambda x: (-x[0], x[1]))
    clamp = lambda s: min(p["hi"], max(p["lo"], s))   # noqa: E731 — 细搜不出这一档的尺度范围
    refined = sorted(((ncc_best(lvc, *att.template(p["coarse"], clamp(s0 * f)))[0], clamp(s0 * f))
                      for _c, s0 in coarse[:TOP_SCALES] for f in REFINE), key=lambda x: (-x[0], x[1]))
    work = p["work"]
    lvw = shot.levels[work]
    widths: set = set()
    for _c, s0 in refined[:2]:
        widths |= set(range(max(1, math.floor(clamp(s0 * (1 - FINE_SPAN)) * work)),
                            math.ceil(clamp(s0 * (1 + FINE_SPAN)) * work) + 1))
    best = (-1.0, 0.0)
    for k in sorted(widths):
        s = k / work
        if not (p["lo"] <= s <= p["hi"]):
            continue
        v = ncc_best(lvw, *att.template(work, s))[0]
        if v > best[0]:
            best = (v, s)
    return round(best[0], 4), best[1]


def _u8(a: np.ndarray) -> np.ndarray:
    return np.clip(a, 0, 255).astype(np.uint8)


def _orb_feats(gray: np.ndarray, width: int):
    cv2 = _cv2()
    h = max(1, round(gray.shape[0] * width / gray.shape[1]))
    kp, d = cv2.ORB_create(nfeatures=ORB_FEATURES).detectAndCompute(_u8(_resize(gray, width, h)), None)
    pts = np.float32([k.pt for k in kp]) / width if kp else np.zeros((0, 2), np.float32)
    return pts, d


def orb_score(shot: Shot, att: Att) -> Optional[tuple[float, str, float]]:
    """兜底: 特征点配对求缩放和平移 (RANSAC, 种子写死, 转角 > 5° 不要), 再按求出的位置把附件中间那块贴回截图,
    算同一个带通相关系数 (只露一部分也行, 至少露出三成)。回 (分数, 档, 显示框宽占截图宽) 或 None。"""
    cv2 = _cv2()
    pa, da = att.orb()
    ps, ds = shot.orb()
    if da is None or ds is None or len(pa) < ORB_MIN or len(ps) < ORB_MIN:
        return None
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, ds, k=2)
    good = [m[0] for m in pairs if len(m) == 2 and m[0].distance < ORB_RATIO * m[1].distance]
    if len(good) < ORB_MIN:
        return None
    src = np.float32([pa[g.queryIdx] for g in good]) * att.frame.shape[1]     # 显示框的像素
    dst = np.float32([ps[g.trainIdx] for g in good])                          # 截图宽 = 1
    cv2.setRNGSeed(ORB_SEED)
    M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=3 / 512, maxIters=2000,
                                         confidence=0.99)
    if M is None or inl is None or int(inl.sum()) < ORB_MIN:
        return None
    if abs(math.degrees(math.atan2(M[1, 0], M[0, 0]))) > ORB_MAX_ANGLE:
        return None
    s = math.hypot(M[0, 0], M[1, 0]) * att.frame.shape[1]
    tier = "big" if s >= TIERS["big"]["lo"] else "thumb"
    width = TIERS[tier]["work"]
    if not (TIERS["thumb"]["lo"] <= s <= TIERS["big"]["hi"]):
        return None
    t, _tn = att.template(width, s)
    if t is None:
        return None
    fx0 = att.frame.shape[1] * (1 - INNER) / 2
    fy0 = att.frame.shape[0] * (1 - INNER) / 2
    x = (M[0, 0] * fx0 + M[0, 1] * fy0 + M[0, 2]) * width
    y = (M[1, 0] * fx0 + M[1, 1] * fy0 + M[1, 2]) * width
    img = shot.levels[width].img
    H, W = img.shape
    th, tw = t.shape
    best = -1.0
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            yy, xx = int(round(y)) + dy, int(round(x)) + dx
            y0, x0, y1, x1 = max(yy, 0), max(xx, 0), min(yy + th, H), min(xx + tw, W)
            if y1 <= y0 or x1 <= x0 or (y1 - y0) * (x1 - x0) < 0.3 * th * tw:
                continue
            a = img[y0:y1, x0:x1] - img[y0:y1, x0:x1].mean()
            b = t[y0 - yy:y1 - yy, x0 - xx:x1 - xx]
            b = b - b.mean()
            den = math.sqrt(float((a * a).sum()) * float((b * b).sum()))
            if den > 1e-9:
                best = max(best, float((a * b).sum()) / den)
    if best < 0:
        return None
    return round(best, 4), tier, s


def pair_record(shot: Shot, att: Optional[Att]) -> Optional[dict]:
    """一张截图对一个附件: 两档的分数 (和显示出来的宽), ORB 兜底的分数。附件缺 / 纹理太少回 None。"""
    if att is None or att.low:
        return None
    big, sb = tier_score(shot, att, "big")
    thumb, st = tier_score(shot, att, "thumb")
    orb = orb_score(shot, att)
    return {"aspect": att.aspect, "big": (big, att.implied(sb)), "thumb": (thumb, att.implied(st)),
            "orb": None if orb is None else (orb[0], orb[1], att.implied(orb[2]))}


# ════════════════════════════════════════════════════════════════════
# 判一张截图、一篇帖 (纯函数; 守卫直接测)
# ════════════════════════════════════════════════════════════════════
def ceil3(x: float) -> float:
    return math.ceil(round(x * 1000, 6)) / 1000


def wilson(k: int, n: int, z: float = Z) -> tuple[float, float]:
    if n <= 0:
        return 0.0, 1.0
    p, z2 = k / n, z * z
    den = 1 + z2 / n
    c = p + z2 / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return max(0.0, (c - m) / den), min(1.0, (c + m) / den)


def percentile(xs: list[float], q: float) -> Optional[float]:
    if not xs:
        return None
    s = sorted(xs)
    return s[max(0, math.ceil(q * len(s)) - 1)]


def is_self_copy(shot_aspect: float, att_aspect: float, implied: float) -> bool:
    return implied >= SELF_COPY_SCALE and abs(shot_aspect - att_aspect) <= SELF_COPY_ASPECT * att_aspect


def classify_shot(shot: dict, thr: dict, orb_ok: bool) -> tuple[str, Optional[str]]:
    """shot = {"aspect": 截图高/宽, "atts": [pair_record 或 None, ...] (按附件的次序), "missing": 几个附件拿不到或比的时候出错}。
    thr = {"big": 门槛或 None, "thumb": 门槛或 None}。大图一档先判, 判不出再小图一档, 再判不出用 ORB (orb_ok 时)。
    回 (first / other / ambiguous / ambiguous_missing / self_copy / self_copy_phone / no_page / no_page_missing, 哪一档判出来的)。
    截图就是最高分那个附件本身的, 拉没拉开、缺没缺附件都回 self_copy (不当证据, I-37 里也不能算「露出来」); 最高分同分的取次序
    靠前的附件, self_copy 只看它。少了对手 (missing > 0) 的, 有附件过了门槛就回 ambiguous_missing, 拉没拉开都一样; 谁都没过门槛
    就回 no_page_missing: 拿不到的那个可能正是截图里的那张, 排第几、露没露出来都说不上 (I-36 里 ambiguous_missing 当 ambiguous 数、
    no_page_missing 当 no_page 数; I-37 两种都记 missing_att)。纹理太少的附件 (None 且不算 missing) 照旧不当对手。"""
    atts = shot["atts"]
    missing = shot.get("missing", 0) > 0
    for via in ("big", "thumb", "orb"):
        if via == "orb" and not orb_ok:
            break
        cand = []
        for j, rec in enumerate(atts):
            if rec is None or rec.get(via) is None:
                continue
            v = rec[via]
            t = thr.get(v[1] if via == "orb" else via)
            cand.append((v[0], j, t, v[-1], rec["aspect"]))
        passing = [c for c in cand if c[2] is not None and c[0] >= c[2]]
        if not passing:
            continue
        top = max(passing, key=lambda c: (c[0], -c[1]))      # 同分的取次序靠前的附件 (self_copy 只看它)
        second = max((c[0] for c in cand if c[1] != top[1]), default=-1.0)
        copy = is_self_copy(shot["aspect"], top[4], top[3])
        if copy:      # 截图就是最高分那个附件本身: 拉没拉开、缺没缺附件都不当证据 (两张差不多的附件拉不开, 也不能在 I-37 里算「露出来」)
            return ("self_copy_phone" if top[4] >= PHONE_RATIO else "self_copy"), via
        if missing:      # 少了对手: 拿不到的那个附件可能正是截图里的那张, 排第几、露没露出来都说不上
            return "ambiguous_missing", via
        if round(top[0] - second, 4) < SEP:      # 分数是 4 位小数: 先取整再比, 0.90 / 0.80 差的是 0.10, 不是 0.0999…
            return "ambiguous", via
        return ("first" if top[1] == 0 else "other"), via
    return ("no_page_missing" if missing else "no_page"), None      # 谁都没过门槛; 缺了附件的另记 (拿不到的那张可能正是截图里的)


def aggregate_post(results: list[str]) -> str:
    """一篇帖几张截图 → 一个结果 (self_copy 那几张先不看; ambiguous_missing 当 ambiguous 数, no_page_missing 当 no_page 数)。"""
    rs = [r for r in results if not r.startswith("self_copy")]
    f, o = "first" in rs, "other" in rs
    if f and o:
        return "ambiguous"
    if f:
        return "first"
    if o:
        return "other"
    if "ambiguous" in rs or "ambiguous_missing" in rs:
        return "ambiguous"
    if any(r.startswith("self_copy") for r in results):
        return "self_copy"
    return "no_page"


def aggregate_i37(results: list[str]) -> str:
    """I-37: 过门槛的分两种数。发布页里露出来 (first / other / ambiguous) 才是证据; 内容配图本身是手机屏比例的 self_copy 两种都不算。
    没露出来、但有截图缺了附件说不上 (ambiguous_missing 过了门槛、no_page_missing 谁都没过) 的记 missing_att: 拿不到的那张可能就是
    笔记截图里的那张 (露出来的、原样放的都可能是它), 不算露出来, 也不进分母。"""
    if any(r in ("first", "other", "ambiguous") for r in results):
        return "exposed"
    if any(r in ("ambiguous_missing", "no_page_missing") for r in results):
        return "missing_att"
    if "self_copy" in results:
        return "self_copy"
    if "self_copy_phone" in results:
        return "self_copy_phone"
    return "no_page"


def shot_margin(shot: dict, thr: dict) -> Optional[float]:
    """「应该对上」那张截图离门槛多远 (两档里最好的那一档, 只看主做法); self_copy 那样的截图不算 (回 None)。"""
    best = None
    for tier in TIER_NAMES:
        t = thr.get(tier)
        if t is None:
            continue
        for rec in shot["atts"]:
            if rec is None:
                continue
            score, implied = rec[tier]
            if tier == "big" and is_self_copy(shot["aspect"], rec["aspect"], implied):
                return None
            m = round(score - t, 4)
            best = m if best is None else max(best, m)
    return best


# ════════════════════════════════════════════════════════════════════
# 门槛和各道关 (纯函数)
# ════════════════════════════════════════════════════════════════════
def threshold_from_negatives(scores: list[float]) -> tuple[Optional[float], Optional[str]]:
    """门槛 = max(0.80, 第二高分 + 0.05); 不到 300 对用最高分 + 0.05; 高过 0.95 → threshold_too_high; 一对都没有 → no_negatives。"""
    if not scores:
        return None, "no_negatives"
    s = sorted(scores, reverse=True)
    base = s[1] if len(s) >= MIN_NEG_PAIRS else s[0]
    t = ceil3(max(FLOOR, base + NEG_MARGIN))
    if t > CAP:
        return None, "threshold_too_high"
    return t, None


def neg_orbs(neg: dict) -> list:
    """一对「不该对上」的兜底分数, 每一档一条 [(分数, 档, 显示宽), ...] (Run.neg_pairs 出的就是这样: 每一档留最高的那条)。
    老的写法 (单独一条, 或 None) 也认: 守卫直接喂的假反例还有这么写的。"""
    o = neg.get("orb")
    if not o:
        return []
    return list(o) if isinstance(o[0], (tuple, list)) else [o]


def orb_per_tier(orbs: list) -> list:
    """一张截图对 B 帖几个附件的兜底分数 → 每一档留最高的那条。两档的门槛各定各的: 只留分数最高的一条会丢掉另一档, 大图一档
    0.90 没过 0.95、小图一档 0.88 过了 0.85, 判定里兜底照样认得出, 反例却数不到 (TV#323 复审)。"""
    best: dict = {}
    for o in orbs:
        if o[1] not in best or o[0] > best[o[1]][0]:
            best[o[1]] = o
    return sorted(best.values(), key=lambda o: o[1])


def neg_orb_over(neg: dict, thr: dict) -> bool:
    """一对「不该对上」的兜底分数有没有哪一档过了那一档的门槛 (那一档判不了 (None) 的不算)。"""
    return any(thr.get(o[1]) is not None and o[0] >= thr[o[1]] for o in neg_orbs(neg))


def neg_over(neg: dict, thr: dict, orb_ok: bool = False) -> bool:
    """一对「不该对上」过没过门槛: 大图、小图两档任一过了就算; orb_ok (这一类判定用兜底) 时, 兜底哪一档的分数过了那一档的门槛
    也算 (每一档按自己的门槛; 那一档判不了 (None) 的不算): 判定里兜底认出来的照样算对上, 反例要一样数。orb_ok 默认关 (兜底不能用的
    类, 兜底的分数不看)。"""
    if any(thr.get(t) is not None and neg.get(t) is not None and neg[t] >= thr[t] for t in TIER_NAMES):
        return True
    return orb_ok and neg_orb_over(neg, thr)


def project_neg_bad(n_pairs: int, n_over: int) -> bool:
    """每个项目自己那一组: 过门槛的超过 1 对、或者超过 2% → project_neg_over。"""
    return n_over > PROJECT_NEG_MAX or (n_pairs > 0 and n_over / n_pairs > PROJECT_NEG_SHARE)


def band_bad(margins: list[float]) -> tuple[bool, int, int]:
    """「应该对上」落在门槛下 0.10 到门槛上 0.05 之间的, 占「过了门槛或离门槛 0.10 以内」的超过一成 → 判不了。"""
    near = [m for m in margins if m >= -BAND_BELOW]
    inband = [m for m in near if m < BAND_ABOVE]
    return (bool(near) and len(inband) / len(near) > BAND_SHARE), len(inband), len(near)


def no_hit_calib(hits: int, compared: int) -> bool:
    return compared > 0 and wilson(hits, compared)[1] < NO_HIT_UPPER


def orb_usable(negs: list[dict], thr: dict) -> bool:
    """「不该对上」那一组用兜底算一遍, 兜底自己有一对过了门槛 (哪一档都按那一档的门槛), 判定就不用兜底。"""
    for n in negs:
        if neg_orb_over(n, thr):
            return False
    return True


def gate_a(matched: int, sampled: int, single_hits: int, single_n: int) -> tuple[bool, float, float]:
    """多图帖「对上任何一个附件」的 Wilson 上界 < 0.7 × 单图帖命中率的 Wilson 下界 → cover_not_in_attachments (回 False)。"""
    up = wilson(matched, sampled)[1]
    lo = wilson(single_hits, single_n)[0]
    return not (up < ATTACH_RATIO * lo), up, lo


def sibling_gate(sibs: list[float], thr: float) -> tuple[Optional[float], dict]:
    """同一篇里没显示的那几张: 过门槛的超过 2% → 门槛提到 max(门槛, 99 分位 + 0.05), 提过 0.95 → None (sibling_too_close)。"""
    n = len(sibs)
    over = sum(1 for s in sibs if s >= thr)
    p99 = percentile(sibs, SIBLING_PCT)
    info = {"n": n, "over": over, "p99": None if p99 is None else round(p99, 3), "raised": False}
    if n == 0 or over / n <= SIBLING_SHARE:
        return thr, info
    new = ceil3(max(thr, p99 + NEG_MARGIN))
    info["raised"] = True
    if new > CAP:
        return None, info
    return new, info


def neg_drift_bad(n_pairs: int, n_over: int) -> bool:
    return n_over > NEG_DRIFT_MAX and n_pairs > 0 and n_over / n_pairs > NEG_DRIFT_SHARE


def i36_verdict(first: int, other: int, gate_reason: Optional[str]) -> tuple[str, Optional[str], dict]:
    decided = first + other
    lo, up = wilson(first, decided)
    info = {"decided": decided, "first_lower": round(lo, 3), "first_upper": round(up, 3)}
    if gate_reason:
        return "cannot_judge", gate_reason, info
    if decided < DECIDED_MIN:
        return "cannot_judge", "too_few_decided", info
    if lo >= FIRST_LOWER:
        return "confirmed", None, info
    if up < NOT_COVER_UPPER:
        return "not_cover", None, info
    return "cannot_judge", "in_between", info


def i37_verdict(exposed: int, self_copy: int, compared: int) -> tuple[str, Optional[str], dict]:
    lo, up = wilson(exposed, compared)
    share = self_copy / compared if compared else 0.0
    info = {"compared": compared, "exposed_lower": round(lo, 3), "exposed_upper": round(up, 3),
            "self_copy_share": round(share, 3)}
    if compared < I37_MIN:
        return "cannot_judge", "too_few", info
    if lo >= I37_LOWER:
        return "own_image", None, info
    if up < I37_UPPER and share < I37_SELF_SHARE:
        return "not_own", None, info
    if share >= I37_SELF_SHARE:
        return "cannot_judge", "self_copy_mostly", info
    return "cannot_judge", "in_between", info


def should_stop(attempted: int, compared: int, decided: int, matched: int, cap: int) -> Optional[str]:
    """判定那一趟一个项目什么时候停 (按当时的门槛数)。"""
    if decided >= STOP_DECIDED:
        return "decided_60"
    if compared >= NO_HIT_FIRST and matched == 0:
        return "no_hit_30"
    if attempted >= cap:
        return "cap"
    return None


# ════════════════════════════════════════════════════════════════════
# 「校准结果」一行 (calibrate 出、verdict 收; 带 sha256 前 8 位)
# ════════════════════════════════════════════════════════════════════
LINE_RE = re.compile(r"cm1;thr=([^;]*);orb=([^;]*);cut=([^;]*);hit=([^;]*);all=([^;]*);prj=([^;]*);cap=([0-9]{1,3});"
                     r"sha=([0-9a-f]{8})")
THR_ITEM = re.compile(r"(D|R)\.(big|thumb):(0\.\d{3}|threshold_too_high|no_negatives|pos_near_threshold)")
ORB_ITEM = re.compile(r"(D|R):(0|1)")
CUT_ITEM = re.compile(r"([A-Za-z0-9_]{1,40})\.(D|R):(no_hit_calib|project_neg_over)")
HIT_ITEM = re.compile(r"(D|R)\.([A-Za-z0-9_]{1,40}):(\d{1,5})/(\d{1,5})")
ALL_ITEM = re.compile(r"(D|R):(\d{1,6})/(\d{1,6})")
PRJ_ITEM = re.compile(r"([A-Za-z0-9_]{1,40})")
LINE_MAX = 4000


def _digest(body: str) -> str:
    return hashlib.sha256(body.encode("ascii")).hexdigest()[:8]


def build_calib_line(thr: dict, orb: dict, cut: dict, hits: dict, projects: list, cap: int) -> str:
    """thr = {(cls, tier): 门槛或原因词}; orb = {cls: bool}; cut = {(project, cls): 原因词}; hits = {(cls, project): (中, 比)};
    projects = 这一趟校准了哪些项目 (判定那一趟只判这些); cap = 每类每项目最多比了几篇单图帖 (max_posts 调低过就小于 60)。"""
    t = ",".join(f"{c}.{tier}:{thr[(c, tier)] if isinstance(thr[(c, tier)], str) else format(thr[(c, tier)], '.3f')}"
                 for c in CLASSES for tier in TIER_NAMES)
    o = ",".join(f"{c}:{1 if orb[c] else 0}" for c in CLASSES)
    k = ",".join(f"{p}.{c}:{r}" for (p, c), r in sorted(cut.items()))
    h = ",".join(f"{c}.{p}:{a}/{b}" for (c, p), (a, b) in sorted(hits.items()))
    tot = {c: [0, 0] for c in CLASSES}
    for (c, _p), (a, b) in hits.items():
        tot[c][0] += a
        tot[c][1] += b
    al = ",".join(f"{c}:{tot[c][0]}/{tot[c][1]}" for c in CLASSES)
    body = f"cm1;thr={t};orb={o};cut={k};hit={h};all={al};prj={','.join(sorted(projects))};cap={int(cap)}"
    return f"{body};sha={_digest(body)}"


def _items(text: str, pat: re.Pattern) -> Optional[list]:
    if text == "":
        return []
    out = []
    for part in text.split(","):
        m = pat.fullmatch(part)
        if not m:
            return None
        out.append(m.groups())
    return out


def parse_calib_line(raw: Optional[str]) -> tuple[Optional[dict], Optional[str], Optional[str]]:
    """回 (解出来的, None, None) 或 (None, calib_missing / calib_bad, 哪里不对的写死的词)。不回显原文。"""
    if raw is None or not raw.strip():
        return None, CALIB_MISSING, "empty"
    line = raw.strip()
    if len(line) > LINE_MAX or not line.isascii():
        return None, CALIB_BAD, "format"
    m = LINE_RE.fullmatch(line)
    if not m:
        return None, CALIB_BAD, "format"
    body = line[:line.rindex(";sha=")]
    if _digest(body) != m.group(8):
        return None, CALIB_BAD, "checksum"
    thr_i, orb_i, cut_i, hit_i, all_i, prj_i = (_items(m.group(i), p) for i, p in
                                               ((1, THR_ITEM), (2, ORB_ITEM), (3, CUT_ITEM), (4, HIT_ITEM), (5, ALL_ITEM),
                                                (6, PRJ_ITEM)))
    if None in (thr_i, orb_i, cut_i, hit_i, all_i, prj_i):
        return None, CALIB_BAD, "format"
    projects = [p for (p,) in prj_i]
    cap = int(m.group(7))
    if len(set(projects)) != len(projects) or not (1 <= cap <= MAX_SINGLE):
        return None, CALIB_BAD, "format"
    thr: dict = {}
    for c, tier, v in thr_i:
        if (c, tier) in thr:
            return None, CALIB_BAD, "format"
        if v[0].isdigit():
            f = float(v)
            if not (FLOOR <= f <= CAP):
                return None, CALIB_BAD, "threshold_range"
            thr[(c, tier)] = f
        else:
            thr[(c, tier)] = v
    if set(thr) != {(c, t) for c in CLASSES for t in TIER_NAMES}:
        return None, CALIB_BAD, "format"
    orb = dict(orb_i)
    if set(orb) != set(CLASSES) or len(orb_i) != 2:
        return None, CALIB_BAD, "format"
    cut = {}
    for p, c, r in cut_i:
        if (p, c) in cut:
            return None, CALIB_BAD, "format"
        cut[(p, c)] = r
    hits = {}
    for c, p, a, b in hit_i:
        a, b = int(a), int(b)
        if (c, p) in hits or a > b:
            return None, CALIB_BAD, "format"
        hits[(c, p)] = (a, b)
    tot = {}
    for c, a, b in all_i:
        tot[c] = (int(a), int(b))
    if set(tot) != set(CLASSES) or len(all_i) != 2:
        return None, CALIB_BAD, "format"
    for c in CLASSES:
        s = (sum(a for (cc, _p), (a, _b) in hits.items() if cc == c), sum(b for (cc, _p), (_a, b) in hits.items() if cc == c))
        if s != tot[c]:
            return None, CALIB_BAD, "inconsistent"
    if not ({p for p, _c in cut} | {p for _c, p in hits}) <= set(projects):
        return None, CALIB_BAD, "inconsistent"
    return {"line": line, "thr": thr, "orb": {c: orb[c] == "1" for c in CLASSES}, "cut": cut, "hits": hits,
            "all": tot, "projects": projects, "cap": cap}, None, None


def class_thresholds(calib: dict, cls: str) -> dict:
    return {t: (v if isinstance(v, float) else None) for (c, t), v in calib["thr"].items() if c == cls}


def class_reason(calib: dict, cls: str) -> Optional[str]:
    """两档都用不了 → 原因词 (第一档的); 至少一档能用 → None。"""
    vals = [calib["thr"][(cls, t)] for t in TIER_NAMES]
    if any(isinstance(v, float) for v in vals):
        return None
    return vals[0]


# ════════════════════════════════════════════════════════════════════
# 取数 (只读: PostgREST GET)
# ════════════════════════════════════════════════════════════════════
_KEYS = {"c0": IMAGE_COLUMNS[0], "c1": IMAGE_COLUMNS[1], "c2": IMAGE_COLUMNS[2], "d0": DEDICATED[0], "d1": DEDICATED[1],
         "d2": DEDICATED[2], "r0": RELATED}
NOTE_COLS = "note_id, project_id, account_id, platform, publish_url, content_sha"
SOURCE_COLS = "note_id, project_id, source_column, n_files"


class Store:
    """生产用: 只有两个只读的 select (truth_vault.v_note_first_image_source、truth_vault.notes 的几列)。"""

    def __init__(self, sb):
        self.sb = sb

    def sources(self) -> list[dict]:
        from _common import fetch_all_pages
        q = self.sb.schema("truth_vault").table("v_note_first_image_source").select(SOURCE_COLS)
        return fetch_all_pages(q, order_by="note_id")

    def notes(self, projects: list[str]) -> list[dict]:
        from _common import fetch_all_pages
        alias = ", ".join(f"{a}:raw_extra->{k}" for a, k in _KEYS.items())
        try:
            q = self.sb.schema("truth_vault").table("notes").select(f"{NOTE_COLS}, {alias}").in_("project_id", projects)
            rows = fetch_all_pages(q, order_by="note_id")
            return [{**{k: r.get(k) for k in NOTE_COLS.split(", ")}, "cols": {name: r.get(a) for a, name in _KEYS.items()}}
                    for r in rows]
        except Exception:  # noqa: BLE001 — PostgREST 不认这种写法时退回取整个 raw_extra (慢一些)
            pass
        q = self.sb.schema("truth_vault").table("notes").select(f"{NOTE_COLS}, raw_extra").in_("project_id", projects)
        rows = fetch_all_pages(q, page_size=200, order_by="note_id")
        return [{**{k: r.get(k) for k in NOTE_COLS.split(", ")},
                 "cols": {name: (r.get("raw_extra") or {}).get(name) for name in _KEYS.values()}} for r in rows]


def _files(cell: Any) -> list[dict]:
    if not isinstance(cell, list):
        return []
    return [f for f in cell if isinstance(f, dict) and isinstance(f.get("file_token"), str) and f["file_token"]]


def _rank(note_id: str) -> str:
    return hashlib.md5((str(note_id) + SEED).encode("utf-8")).hexdigest()


class Post:
    __slots__ = ("note_id", "project", "rank", "key", "sha", "account", "cls", "shots", "atts", "n_files", "source",
                 "i37_shots", "rel_shots")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))


def build_posts(sources: list[dict], notes: list[dict], projects: Optional[set]) -> tuple[list[Post], dict]:
    """有首图的帖 → Post (只在内存里; 报告里只出计数)。"""
    src = {r.get("note_id"): r for r in sources}
    skipped: Counter = Counter()
    douyin: Counter = Counter()
    out = []
    for n in notes:
        s = src.get(n.get("note_id"))
        if s is None:
            continue
        pid = n.get("project_id")
        if not isinstance(pid, str) or not PROJECT_RE.fullmatch(pid):
            skipped["bad_project_id"] += 1
            continue
        if projects is not None and pid not in projects:
            continue
        platform = (n.get("platform") or "").strip()
        if pid == LNKT or platform == "douyin":
            douyin[pid] += 1
            continue
        if platform not in ("", "xiaohongshu"):
            skipped["other_platform"] += 1
            continue
        cols = n.get("cols") or {}
        column = s.get("source_column")
        files = _files(cols.get(column))
        atts = files[:MAX_FILES]      # 只比前 6 个; 总数记进 n_files: 第 6 个以后的不下载、不比, 比的时候算缺了对手 (Run.fetch 补 None)
        if not atts:
            skipped["no_attachment"] += 1
            continue
        ded = next((_files(cols.get(c)) for c in DEDICATED if _files(cols.get(c))), [])
        rel = _files(cols.get(RELATED))[:MAX_FILES]
        link = (n.get("publish_url") or "").strip()
        sha = (n.get("content_sha") or "").strip()
        out.append(Post(note_id=n["note_id"], project=pid, rank=_rank(n["note_id"]), key=link or (f"sha:{sha}" if sha else n["note_id"]),
                        sha=sha, account=(n.get("account_id") or "").strip(), cls="D" if ded else ("R" if rel else None),
                        shots=(ded[:MAX_FILES] if ded else rel), atts=atts, n_files=len(files), source=column,
                        i37_shots=_files(cols.get(DEDICATED[0]))[:MAX_FILES], rel_shots=rel))
    out.sort(key=lambda p: (p.project, p.rank))
    return out, {"skipped": dict(skipped), "skipped_douyin": dict(douyin)}


def dedup(posts: list[Post]) -> list[Post]:
    seen, out = set(), []
    for p in sorted(posts, key=lambda p: p.rank):
        if p.key in seen:
            continue
        seen.add(p.key)
        out.append(p)
    return out


# ════════════════════════════════════════════════════════════════════
# 下载 (飞书, 只在内存里)
# ════════════════════════════════════════════════════════════════════
class RateLimiter:
    def __init__(self, per_s: float = RATE_PER_S):
        self.gap = 1.0 / per_s
        self.lock = threading.Lock()
        self.next = 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            at = max(now, self.next)
            self.next = at + self.gap
        if at > now:
            time.sleep(at - now)


def polite_get(limiter: RateLimiter, base_get: Optional[Callable] = None, sleep: Callable = time.sleep) -> Callable:
    """给 feishu_media.download 的 http_get: 每次请求先排队 (每秒最多 3 个); 429 / 5xx 退避再试 (等 x-ogw-ratelimit-reset 秒,
    没有就 1 / 2 / 4 秒), 最多试 4 次。"""
    def get(url, **kw):
        g = base_get
        if g is None:
            import requests
            g = requests.get
        resp = None
        for attempt in range(4):
            limiter.wait()
            resp = g(url, **kw)
            st = int(getattr(resp, "status_code", 0) or 0)
            if (st == 429 or 500 <= st < 600) and attempt < 3:
                wait = 2 ** attempt
                try:
                    hdr = (getattr(resp, "headers", None) or {}).get("x-ogw-ratelimit-reset")
                    if hdr is not None and str(hdr).isdigit():
                        wait = max(1, min(int(hdr), 30))
                except Exception:  # noqa: BLE001
                    pass
                try:
                    resp.close()
                except Exception:  # noqa: BLE001
                    pass
                sleep(wait)
                continue
            return resp
        return resp
    return get


def default_downloader() -> Callable[[dict], bytes]:
    import feishu_media
    from sync_feishu_notes_to_truth_vault import FeishuClient

    class _Locked(FeishuClient):
        _lock = threading.Lock()

        def _ensure_token(self):
            with self._lock:
                return super()._ensure_token()

    client = _Locked(os.environ["FEISHU_APP_ID"], os.environ["FEISHU_APP_SECRET"])
    get = polite_get(RateLimiter())
    return lambda f: feishu_media.download(client, f, MAX_INPUT_BYTES, http_get=get)


# ════════════════════════════════════════════════════════════════════
# 一趟
# ════════════════════════════════════════════════════════════════════
class Abort(Exception):
    pass


class Run:
    def __init__(self, *, posts: list[Post], download: Callable[[dict], bytes], workers: int, deadline: float,
                 prepare_shot: Callable = None, prepare_att: Callable = None, pair: Callable = None,
                 check: Callable = None):
        self.posts = posts
        self.download = download
        self.workers = workers
        self.deadline = deadline
        self.prepare_shot = prepare_shot or (lambda b, f: decode_shot(b, FI.decode_as(f)))
        self.prepare_att = prepare_att or (lambda b, f: Att(decode_gray(b, ATT_LONG, FI.decode_as(f))))
        self.pair = pair or pair_record
        self.check = check or selfcheck        # 守卫换成假的 (只测流程时); 生产里永远是真的自检
        self.lock = threading.Lock()
        self.dl = Counter()
        self.dl_ok = 0
        self.refused_head = 0
        self.abort = False
        self.hit_deadline = False

    # ── 下载 + 解图 ──
    def _get(self, f: dict) -> Optional[bytes]:
        if self.abort:
            raise Abort()
        kind = FI.file_kind(f)
        if kind == "video":
            with self.lock:
                self.dl["video"] += 1
            return None
        try:
            data = self.download(f)
        except Exception as exc:  # noqa: BLE001 — 只留状态词
            st = getattr(exc, "status", None)
            st = st if isinstance(st, str) and re.fullmatch(r"[a-z_]{1,32}", st) else type(exc).__name__[:32]
            with self.lock:
                self.dl[st] += 1
                if self.dl_ok == 0 and st in ("auth_failed", "no_permission"):
                    self.refused_head += 1
                    if self.refused_head >= HEAD_REFUSALS:
                        self.abort = True
            return None
        with self.lock:
            self.dl_ok += 1
            self.dl["ok"] += 1
        return data

    def fetch(self, post: Post, shots: list[dict], *, atts: bool = True) -> dict:
        """回 {"status", "atts": [Att 或 None], "shots": [Shot]}; 第一个附件拿不到 → 这一篇不比。
        第 6 个以后的附件 (post.n_files 比 post.atts 多出来的) 不下载, 每个补一个 None: shot_records 把它们算成缺了对手。"""
        out: dict = {"status": "ok", "atts": [], "shots": []}
        if atts:
            for i, f in enumerate(post.atts):
                b = self._get(f)
                a = None
                if b is not None:
                    try:
                        a = self.prepare_att(b, f)
                    except CoverError as e:
                        with self.lock:
                            self.dl[f"att_{e.status}"] += 1
                    except Exception:  # noqa: BLE001 — 一个怪文件不能让一整趟崩掉 (报错里可能有数据, 只记写死的词)
                        with self.lock:
                            self.dl["att_error"] += 1
                if a is None and i == 0:
                    out["status"] = "first_unavailable"
                    return out
                out["atts"].append(a)
            out["atts"] += [None] * max(0, (post.n_files or 0) - len(post.atts))      # 没比的那几个: 不下载, 算拿不到
        for f in shots:
            b = self._get(f)
            if b is None:
                continue
            try:
                out["shots"].append(self.prepare_shot(b, f))
            except CoverError as e:
                with self.lock:
                    self.dl[f"shot_{e.status}"] += 1
            except Exception:  # noqa: BLE001 — 同上
                with self.lock:
                    self.dl["shot_error"] += 1
        if not out["shots"]:
            out["status"] = "no_screenshot"
        return out

    def pair_checked(self, shot, att) -> tuple[Optional[dict], bool]:
        """比一对; 出了异常 (怪形状的图、OpenCV 报错、内存不够) 这一对当没比, 记 pair_error, 不让一整趟崩掉。回 (记录或 None, 出没出错)。"""
        try:
            return self.pair(shot, att), False
        except Exception:  # noqa: BLE001
            with self.lock:
                self.dl["pair_error"] += 1
            return None, True

    def safe_pair(self, shot, att) -> Optional[dict]:
        return self.pair_checked(shot, att)[0]

    def shot_records(self, shot: Shot, atts: list) -> dict:
        """一张截图对这一篇的每个附件。拿不到的附件 (None: 下载失败、解不开、是视频、第 6 个以后没比的) 和比的时候出错的数进 missing:
        少一个对手就说不上「拉开了」。"""
        recs, missing = [], 0
        for a in atts:
            rec, failed = (None, True) if a is None else self.pair_checked(shot, a)
            missing += failed
            recs.append(rec)
        return {"aspect": shot.aspect, "atts": recs, "missing": missing}

    def time_up(self) -> bool:
        if time.monotonic() > self.deadline:
            self.hit_deadline = True
            return True
        return False

    def run_projects(self, fn: Callable, projects: list[str]) -> dict:
        with ThreadPoolExecutor(max_workers=max(1, self.workers)) as ex:
            return dict(zip(projects, ex.map(fn, projects)))

    # ── 负例 ──
    def neg_partners(self, a: Post, prev: deque, k: int) -> list:
        out = []
        for b_post, b_atts in reversed(prev):
            if len(out) >= k:
                break
            out.append((b_post, b_atts))
        return out

    def neg_pairs(self, a_post: Post, a_atts: list, shots: list, partners: list) -> tuple[list[dict], Counter]:
        recs, excluded = [], Counter()
        for b_post, b_atts in partners:
            if a_post.key == b_post.key:
                excluded["same_link"] += 1
                continue
            if a_post.sha and a_post.sha == b_post.sha:
                excluded["same_text"] += 1
                continue
            if any(x is not None and y is not None and bin(x.dhash ^ y.dhash).count("1") <= DHASH_SAME_BITS
                   for x in a_atts for y in b_atts):
                excluded["same_image"] += 1
                continue
            same_acc = bool(a_post.account) and a_post.account == b_post.account
            for sh in shots:
                rs = [self.safe_pair(sh, b) for b in b_atts]
                rs = [r for r in rs if r is not None]
                if not rs:
                    continue
                orbs = [r["orb"] for r in rs if r["orb"] is not None]
                recs.append({"project": a_post.project, "cls": a_post.cls, "same_account": same_acc,
                             "big": max(r["big"][0] for r in rs), "thumb": max(r["thumb"][0] for r in rs),
                             "orb": orb_per_tier(orbs)})
        return recs, excluded


# ── 自检 ──────────────────────────────────────────────────────────────
def synth_page(att_gray: np.ndarray, *, flip: bool = False, rotate: bool = False, width: int = 1080, height: int = 2340) -> bytes:
    """合成一张手机详情页: 状态栏、头像、居中裁成 3:4–4:3 的图铺满宽、下面几行字; JPEG 重新压缩。rotate: 像素转 90° 存、
    EXIF 方向写 6 (解图要按 EXIF 摆回来才对得上)。"""
    from PIL import Image, ImageDraw
    h, w = att_gray.shape
    asp = h / w
    fw, fh = (w, w * FRAME_MAX) if asp > FRAME_MAX else ((h / FRAME_MIN, h) if asp < FRAME_MIN else (w, h))
    x0, y0 = int(round((w - fw) / 2)), int(round((h - fh) / 2))
    frame = Image.fromarray(_u8(att_gray[y0:y0 + int(round(fh)), x0:x0 + int(round(fw))]))
    page = Image.new("L", (width, height), 246)
    d = ImageDraw.Draw(page)
    d.rectangle([0, 0, width, 70], fill=236)
    d.rectangle([40, 24, 120, 48], fill=40)
    d.ellipse([30, 100, 120, 190], fill=120)
    d.rectangle([140, 130, 420, 165], fill=50)
    d.rounded_rectangle([width - 220, 115, width - 40, 180], radius=30, outline=60, width=4)
    ph = int(width * frame.size[1] / frame.size[0])
    img = frame.resize((width, ph), Image.LANCZOS)
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    page.paste(img, (0, 220))
    y = 220 + ph + 60
    k = 0
    while y < height - 160:
        d.rectangle([40, y, 40 + 300 + (k * 137) % (width - 400), y + 32], fill=60)
        y += 58
        k += 1
    buf = io.BytesIO()
    if rotate:
        ex = Image.Exif()
        ex[0x0112] = 6
        page.transpose(Image.ROTATE_90).save(buf, format="JPEG", quality=80, exif=ex.tobytes())
    else:
        page.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def synth_copy(att_gray: np.ndarray, width: int = 900) -> bytes:
    from PIL import Image
    h, w = att_gray.shape
    im = Image.fromarray(_u8(att_gray)).resize((width, max(1, round(h * width / w))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=82)
    return buf.getvalue()


def _big_only(shot: Shot, att: Optional[Att]) -> Optional[dict]:
    if att is None:
        return None
    v, s = tier_score(shot, att, "big")
    return {"aspect": att.aspect, "big": (v, att.implied(s)), "thumb": None, "orb": None}


def selfcheck(run: Run, candidates: list[dict]) -> dict:
    """真附件 → 合成页面 → 走和截图同一条解图路: 必须认成对的那个、分过 0.80; 左右翻转之后不过 0.80; 原样缩放重压的要认成 self_copy。
    满 20 页时容 2 页认不出 (真图里偶尔有纹理怪的, 不是代码的错; 12-03 判定那一趟 18/20 就停了); 翻转、self_copy 一张都不容。
    代码的错会错一大片: 解图不按 EXIF 摆正, 转过 90° 存的那一半 (10 页) 全认不出。认不出的那几页按「认成什么 | 转没转过」
    计数 (page_miss_kinds, 只有计数), 好看出是零星几张图怪, 还是错在某一类页上。"""
    thr = {"big": FLOOR, "thumb": FLOOR}
    shot_of = decode_shot            # 和生产的截图同一条解图路 (宽高比也用截之前整张的)
    grays = []
    skipped = 0
    for f in candidates[:SELFCHECK_CANDIDATES]:
        try:
            b = run._get(f)
        except Abort:               # 飞书开头就拒: 不再试, 由 main 报 feishu_refused
            break
        if b is None:
            continue
        try:
            g = decode_gray(b, ATT_LONG, FI.decode_as(f))
            a = Att(g)
            if a.low or not (SHOT_MIN_ASPECT <= a.aspect <= SHOT_MAX_ASPECT):   # 原样缩放之后当不了截图的形状, 测不了 self_copy
                continue
            mirror = shot_of(synth_copy(g[:, ::-1].copy()))
            if tier_score(mirror, a, "big")[0] >= 0.6:      # 本来就左右对称的图翻转了也对得上, 测不出方向的错
                continue
        except Exception:  # noqa: BLE001 — 解不开、形状怪的附件换下一个 (只数个数)
            skipped += 1
            continue
        grays.append((g, a))
        if len(grays) >= SELFCHECK_PAGES + 1:
            break
    info = {"candidates": min(len(candidates), SELFCHECK_CANDIDATES), "usable": len(grays), "skipped": skipped, "pages": 0,
            "pages_ok": 0, "flips_ok": 0, "copies": 0, "copies_ok": 0, "page_miss_kinds": {}}
    if not candidates:
        info["status"] = "nothing_to_check"
        return info
    if not grays:
        info.update({"status": "failed", "reason": "no_usable_attachment"})
        return info
    for i, (g, a) in enumerate(grays[:SELFCHECK_PAGES]):
        other = grays[(i + 1) % len(grays)][1] if len(grays) > 1 else None
        page = shot_of(synth_page(g, rotate=(i % 2 == 1)))
        res, _via = classify_shot({"aspect": page.aspect, "atts": [_big_only(page, a), _big_only(page, other)]}, thr, False)
        info["pages"] += 1
        info["pages_ok"] += res == "first"
        if res != "first":
            kind = f"{res}|{'rotated' if i % 2 == 1 else 'plain'}"
            info["page_miss_kinds"][kind] = info["page_miss_kinds"].get(kind, 0) + 1
        flip = shot_of(synth_page(g, flip=True))
        info["flips_ok"] += tier_score(flip, a, "big")[0] < FLOOR
    for g, a in grays[:SELFCHECK_COPIES]:
        cp = shot_of(synth_copy(g))
        res, _via = classify_shot({"aspect": cp.aspect, "atts": [_big_only(cp, a)]}, thr, False)
        info["copies"] += 1
        info["copies_ok"] += res.startswith("self_copy")
    misses = SELFCHECK_PAGE_MISSES if info["pages"] >= SELFCHECK_PAGES else 0
    info["page_misses_allowed"] = misses
    ok = info["pages_ok"] >= info["pages"] - misses and info["flips_ok"] == info["pages"] and info["copies_ok"] == info["copies"]
    info["status"] = "ok" if ok else "failed"
    return info


def firsts_round_robin(groups: list[list[Post]]) -> list[dict]:
    """自检用的真附件: 先每个项目排第一的帖, 再按次序往下 (只取每篇的第一个附件)。"""
    out, i = [], 0
    while len(out) < SELFCHECK_CANDIDATES and any(i < len(g) for g in groups):
        out += [g[i].atts[0] for g in groups if i < len(g)]
        i += 1
    return out[:SELFCHECK_CANDIDATES]


def _q(xs: list[float]) -> dict:
    if not xs:
        return {"n": 0}
    s = sorted(xs)
    return {"n": len(s), "p50": round(percentile(s, 0.5), 3), "p90": round(percentile(s, 0.9), 3),
            "p99": round(percentile(s, 0.99), 3), "second": round(s[-2], 3) if len(s) > 1 else None, "max": round(s[-1], 3)}


# ── 校准 ──────────────────────────────────────────────────────────────
def calibrate(run: Run, cap: int) -> dict:
    by_proj: dict = defaultdict(list)
    for cls in CLASSES:
        for pid in sorted({p.project for p in run.posts}):
            group = dedup([p for p in run.posts if p.project == pid and p.cls == cls and p.n_files == 1])
            by_proj[pid] += group[:cap]
    projects = sorted(by_proj)
    sc = run.check(run, firsts_round_robin([sorted(by_proj[p], key=lambda q: q.rank) for p in projects]))
    if sc["status"] == "failed" or run.abort:
        return {"selfcheck": sc}

    def work(pid: str) -> dict:
        posts = sorted(by_proj[pid], key=lambda q: q.rank)
        prev: deque = deque(maxlen=max(NEG_PARTNERS.values()))
        res = {"pos": [], "neg": [], "status": Counter(), "excluded": Counter(), "ended": "done"}
        for post in posts:
            if run.abort or run.time_up():
                res["ended"] = "deadline" if not run.abort else "aborted"
                break
            try:
                got = run.fetch(post, post.shots)
            except Abort:
                res["ended"] = "aborted"
                break
            res["status"][(post.cls, got["status"])] += 1
            if got["status"] != "ok":
                continue
            att = got["atts"][0]
            if att.low:
                res["status"][(post.cls, "low_texture")] += 1
            elif pid not in I37_PROJECTS:
                shot_recs = [run.shot_records(s, got["atts"]) for s in got["shots"]]
                if all(r is None for s in shot_recs for r in s["atts"]):      # 每一对都比的时候出错: 和判定那一趟一样当没比 (不进 compared / 命中数)
                    res["status"][(post.cls, "low_texture")] += 1
                else:
                    res["pos"].append({"cls": post.cls, "shots": shot_recs})
            recs, exc = run.neg_pairs(post, got["atts"], got["shots"], run.neg_partners(post, prev, NEG_PARTNERS[post.cls]))
            res["neg"] += recs
            res["excluded"] += exc
            prev.append((post, got["atts"]))
        return res

    per = run.run_projects(work, projects)
    return finish_calibration(per, sc, cap)


def finish_calibration(per: dict, sc: dict, cap: int = MAX_SINGLE) -> dict:
    """把每个项目的分数合起来定门槛、过各道关、出「校准结果」一行。只用数, 守卫可以直接喂假分数。
    per 的键就是这一趟校准了的项目 (一篇单图帖都没有的也算), 写进那一行的 prj=; 判定那一趟只判这些项目。"""
    out: dict = {"selfcheck": sc, "classes": {}, "projects": {}}
    thr_line, orb_line, cut, hits = {}, {}, {}, {}
    for cls in CLASSES:
        negs = [n for r in per.values() for n in r["neg"] if n["cls"] == cls]
        clean = [n for n in negs if not n["same_account"]]
        same = [n for n in negs if n["same_account"]]
        thr, info = {}, {"negatives": {}, "same_account": {"pairs": len(same)}}
        for tier in TIER_NAMES:
            t, why = threshold_from_negatives([n[tier] for n in clean])
            thr[tier] = t
            thr_line[(cls, tier)] = t if t is not None else why
            info["negatives"][tier] = {**_q([n[tier] for n in clean]), "threshold": t, "reason": why,
                                       "rule": "second" if len(clean) >= MIN_NEG_PAIRS else "max"}
        orb_ok = orb_usable(clean, thr)
        orb_line[cls] = orb_ok
        # 过没过门槛和判定一样按这一类的兜底开关数。每个项目自己那一组 (下面 neg_over) 是 clean 的一部分: 兜底能用 (orb_ok) 就是
        # clean 里兜底一对都没过门槛 (orb_usable 和 neg_over 兜底那一半是同一个条件), 所以开不开它数出来一样 (守卫 §3 拿随机反例核了)。
        # 同账号的不在 clean 里, 兜底能用时兜底过门槛的同账号对子也算上 (只给人看, 不定门槛、不砍项目)。
        info["same_account"]["over"] = sum(1 for n in same if neg_over(n, thr, orb_ok))
        info["orb"] = {"usable": orb_ok, "neg_over": sum(1 for n in clean if neg_orb_over(n, thr))}
        pos = [p for r in per.values() for p in r["pos"] if p["cls"] == cls]
        margins = []
        for p in pos:
            ms = [m for m in (shot_margin(s, thr) for s in p["shots"]) if m is not None]
            if ms:
                margins.append(max(ms))
        bad, nin, nnear = band_bad(margins)
        info["band"] = {"in_band": nin, "near_or_above": nnear, "bad": bad}
        for tier in TIER_NAMES:
            info["positives_" + tier] = _q([max((r[tier][0] for s in p["shots"] for r in s["atts"] if r is not None),
                                                default=-1.0) for p in pos])
        if bad:      # 这一类整体判不了; 下面的命中数照样按算出来的门槛数 (只给人看)
            for tier in TIER_NAMES:
                thr_line[(cls, tier)] = "pos_near_threshold"
        info["thresholds"] = {t: thr_line[(cls, t)] for t in TIER_NAMES}
        out["classes"][cls] = info
        for pid, r in sorted(per.items()):
            st = Counter({k[1]: v for k, v in r["status"].items() if k[0] == cls})
            mine = [p for p in r["pos"] if p["cls"] == cls]
            own = [n for n in r["neg"] if n["cls"] == cls and not n["same_account"]]
            if not mine and not own and not st:
                continue
            res = Counter()
            orb_n = 0
            for p in mine:
                rs = [classify_shot(s, thr, orb_ok) for s in p["shots"]]
                agg = aggregate_post([x[0] for x in rs])
                res[agg] += 1
                if agg == "first" and all(v == "orb" for x, v in rs if x == "first"):
                    orb_n += 1
            compared = len(mine)
            entry = {"posts": sum(v for k, v in st.items() if k != "low_texture"), "compared": compared, "hits": res["first"], "self_copy": res["self_copy"],
                     "no_page": res["no_page"], "orb": orb_n, "status": dict(st),
                     "hit_upper": round(wilson(res["first"], compared)[1], 3) if compared else None,
                     "neg_pairs": len(own), "neg_over": sum(1 for n in own if neg_over(n, thr, orb_ok)), "cut": None}
            if pid not in I37_PROJECTS and compared:
                hits[(cls, pid)] = (res["first"], compared)
            if cls == "R" and pid not in I37_PROJECTS and no_hit_calib(res["first"], compared):
                entry["cut"] = cut[(pid, cls)] = "no_hit_calib"
            elif project_neg_bad(entry["neg_pairs"], entry["neg_over"]):
                entry["cut"] = cut[(pid, cls)] = "project_neg_over"
            out["projects"].setdefault(pid, {})[cls] = entry
            out["projects"][pid]["ended"] = r["ended"]
            out["projects"][pid]["excluded_neg"] = dict(r["excluded"])
    d_tot = [h for (c, _p), h in hits.items() if c == "D"]
    out["warnings"] = []
    if d_tot and sum(a for a, _b in d_tot) < 0.60 * sum(b for _a, b in d_tot):
        out["warnings"].append("dedicated_hit_rate_below_0_60")
    complete = all(r["ended"] == "done" for r in per.values())
    out["complete"] = complete
    out["calib_line"] = build_calib_line(thr_line, orb_line, cut, hits, sorted(per), cap) if complete else None
    return out


# ── 判定 ──────────────────────────────────────────────────────────────
def verdict(run: Run, calib: dict, cap_multi: int, cap_i37: int) -> dict:
    projects = sorted({p.project for p in run.posts})
    calibrated = set(calib["projects"])
    copied = {c: class_thresholds(calib, c) for c in CLASSES}
    plan, pre = {}, {}
    for pid in projects:
        posts = dedup([p for p in run.posts if p.project == pid and p.n_files >= 2 and p.cls is not None])
        keep = []
        skipped = Counter()
        for p in posts:
            # 校准那一趟没跑这个项目 (只跑了几个项目)、校准砍掉的、两档都判不了的类: 不下载
            why = ("not_calibrated" if pid not in calibrated else None) or calib["cut"].get((pid, p.cls)) or \
                class_reason(calib, p.cls)
            if why:
                skipped[why] += 1
            else:
                keep.append(p)
        plan[pid] = keep
        pre[pid] = skipped
    # I-37 比的是笔记截图 (D 类): 同样, 没校准的项目、D 类两档都判不了、这个项目的 D 类校准砍了, 一篇都不下载
    i37_plan, i37_pre = {}, {}
    for pid in projects:
        if pid not in I37_PROJECTS:
            continue
        posts = dedup([p for p in run.posts if p.project == pid and p.source == I37_IMAGE and p.i37_shots])[:cap_i37]
        why = ("not_calibrated" if pid not in calibrated else None) or class_reason(calib, "D") or calib["cut"].get((pid, "D"))
        i37_plan[pid] = [] if why else posts
        i37_pre[pid] = {why: len(posts)} if why and posts else {}
    sc = run.check(run, firsts_round_robin([plan[p] for p in projects] + [i37_plan[p] for p in sorted(i37_plan)]))
    if sc["status"] == "failed" or run.abort:
        return {"selfcheck": sc}

    def work36(pid: str) -> dict:
        res = {"posts": [], "neg": [], "status": Counter(), "excluded": Counter(), "stopped": None}
        prev: deque = deque(maxlen=1)
        attempted = compared = decided = matched = 0
        for post in plan[pid]:
            why = should_stop(attempted, compared, decided, matched, cap_multi)
            if why:
                res["stopped"] = why
                break
            if run.abort or run.time_up():
                res["stopped"] = "deadline" if not run.abort else "aborted"
                break
            attempted += 1
            try:
                got = run.fetch(post, post.shots)
            except Abort:
                res["stopped"] = "aborted"
                break
            res["status"][got["status"]] += 1
            if got["status"] != "ok":
                continue
            shots = [run.shot_records(s, got["atts"]) for s in got["shots"]]
            if all(r is None for s in shots for r in s["atts"]):
                res["status"]["low_texture"] += 1
                prev.append((post, got["atts"]))
                continue
            compared += 1
            res["posts"].append({"cls": post.cls, "shots": shots})
            agg = aggregate_post([classify_shot(s, copied[post.cls], calib["orb"][post.cls])[0] for s in shots])
            decided += agg in ("first", "other")
            matched += agg in ("first", "other", "ambiguous")
            recs, exc = run.neg_pairs(post, got["atts"], got["shots"], run.neg_partners(post, prev, 1))
            res["neg"] += recs
            res["excluded"] += exc
            prev.append((post, got["atts"]))
        else:
            res["stopped"] = should_stop(attempted, compared, decided, matched, cap_multi) or "exhausted"
        return res

    def work37(pid: str) -> dict:
        res = {"posts": [], "status": Counter(), "ended": "done"}
        for post in i37_plan[pid]:
            if run.abort or run.time_up():
                res["ended"] = "deadline" if not run.abort else "aborted"
                break
            try:
                got = run.fetch(post, post.i37_shots)
                rel = run.fetch(post, post.rel_shots, atts=False)["shots"] if post.rel_shots else []
            except Abort:
                res["ended"] = "aborted"
                break
            res["status"][got["status"]] += 1
            if got["status"] != "ok":
                continue
            d = [run.shot_records(s, got["atts"]) for s in got["shots"]]
            if all(r is None for s in d for r in s["atts"]):
                res["status"]["low_texture"] += 1
                continue
            res["posts"].append({"D": d, "R": [run.shot_records(s, got["atts"]) for s in rel]})
        return res

    per36 = run.run_projects(work36, [p for p in projects if plan[p]])
    per37 = run.run_projects(work37, [p for p in i37_plan if i37_plan[p]])
    return finish_verdict(calib, plan, pre, per36, i37_plan, per37, sc, i37_pre)


def finish_verdict(calib: dict, plan: dict, pre: dict, per36: dict, i37_plan: dict, per37: dict, sc: dict,
                   i37_pre: Optional[dict] = None) -> dict:
    out: dict = {"selfcheck": sc, "thresholds": {}, "neg_drift": {}, "i36": {}, "i37": {}}
    final = {c: dict(class_thresholds(calib, c)) for c in CLASSES}
    class_bad: dict = {c: class_reason(calib, c) for c in CLASSES}
    # b: 同一篇里没显示的那几张
    for c in CLASSES:
        info = {}
        for tier in TIER_NAMES:
            t = final[c][tier]
            if t is None:
                info[tier] = {"copied": calib["thr"][(c, tier)]}
                continue
            sibs = []
            for r in per36.values():
                for p in r["posts"]:
                    if p["cls"] != c:
                        continue
                    for s in p["shots"]:
                        sc_ = [(rec[tier][0], j) for j, rec in enumerate(s["atts"]) if rec is not None]
                        if len(sc_) < 2:
                            continue
                        top = max(sc_)
                        if round(top[0] - t, 4) >= SIBLING_ABOVE:
                            sibs.append(max(v for v, j in sc_ if j != top[1]))
            new, sinfo = sibling_gate(sibs, t)
            final[c][tier] = new
            info[tier] = {"copied": t, "final": new, "sibling": sinfo}
        if class_bad[c] is None and all(final[c][t] is None for t in TIER_NAMES):
            class_bad[c] = "sibling_too_close"
        out["thresholds"][c] = info
        # 判定那一趟自己配的反例 (按抄进来的门槛数)
        negs = [n for r in per36.values() for n in r["neg"] if n["cls"] == c]
        clean = [n for n in negs if not n["same_account"]]
        copied = class_thresholds(calib, c)
        orb_c = calib["orb"][c]       # 这一类判定用兜底的, 兜底认出来的照样算对上: 反例里兜底过了门槛的也算 (Codex 在 TV#323 提的)
        over = sum(1 for n in clean if neg_over(n, copied, orb_c))
        drift = neg_drift_bad(len(clean), over)
        out["neg_drift"][c] = {"pairs": len(clean), "over": over, "bad": drift,
                               "same_account_pairs": len(negs) - len(clean),
                               "same_account_over": sum(1 for n in negs if n["same_account"] and neg_over(n, copied, orb_c))}
        if drift and class_bad[c] is None:
            class_bad[c] = "neg_drift"
    pooled = {c: calib["all"][c] for c in CLASSES}
    for pid in sorted(p for p in set(plan) | set(pre) if plan.get(p) or pre.get(p)):
        r = per36.get(pid)
        entry: dict = {"skipped_before_download": dict(pre.get(pid, {}))}
        if r is None:
            reasons = list(pre.get(pid, {}))
            entry.update({"verdict": "cannot_judge", "reason": reasons[0] if reasons else "no_posts"})
            out["i36"][pid] = entry
            continue
        counts = {c: Counter() for c in CLASSES}
        orb_n = 0
        for p in r["posts"]:
            c = p["cls"]
            if class_bad[c]:
                counts[c]["class_unusable"] += 1
                continue
            rs = [classify_shot(s, final[c], calib["orb"][c]) for s in p["shots"]]
            agg = aggregate_post([x[0] for x in rs])
            counts[c][agg] += 1
            counts[c]["compared"] += 1
            if agg in ("first", "other") and all(v == "orb" for x, v in rs if x in ("first", "other")):
                orb_n += 1
        gate_reason = None
        gates = {}
        if not any(counts[c]["compared"] for c in CLASSES):      # 能用的帖一篇都没剩: 说是哪一类的原因
            gate_reason = next((class_bad[c] for c in CLASSES if counts[c]["class_unusable"]), None) or \
                next(iter(pre.get(pid, {})), None)
        for c in CLASSES:
            k = counts[c]
            if not k["compared"]:
                continue
            single = calib["hits"].get((c, pid))
            src = "project"
            if single is None or single[1] < POOL_MIN_SINGLE:
                single, src = pooled[c], "pooled"
            ok, up, lo = gate_a(k["first"] + k["other"] + k["ambiguous"], k["compared"], single[0], single[1])
            gates[c] = {"multi_upper": round(up, 3), "single_lower": round(lo, 3), "single_from": src, "pass": ok}
            if not ok:
                gate_reason = gate_reason or "cover_not_in_attachments"
        first = sum(counts[c]["first"] for c in CLASSES)
        other = sum(counts[c]["other"] for c in CLASSES)
        if r["stopped"] == "no_hit_30":
            gate_reason = "no_hit_30"
        elif r["stopped"] in ("deadline", "aborted"):
            gate_reason = "incomplete"
        v, why, info = i36_verdict(first, other, gate_reason)
        entry.update({"classes": {c: dict(counts[c]) for c in CLASSES if counts[c]}, "orb": orb_n, "gate_a": gates,
                      "status": dict(r["status"]), "excluded_neg": dict(r["excluded"]), "stopped": r["stopped"],
                      **info, "verdict": v, "reason": why})
        if pid in I37_PROJECTS:
            entry["only_if_i37_own_image"] = True
        out["i36"][pid] = entry
    # I-37 问的是「内容配图露没露出来」, 不分第几张: 用抄进来的门槛 (同篇第二名那道关只管多图帖排第几); 门槛抄错 (neg_drift) 照样不判
    thr_d, thr_r = class_thresholds(calib, "D"), class_thresholds(calib, "R")
    bad37 = {c: class_reason(calib, c) or ("neg_drift" if out["neg_drift"][c]["bad"] else None) for c in CLASSES}
    for pid in sorted(i37_plan):
        skipped = dict((i37_pre or {}).get(pid, {}))
        r = per37.get(pid)
        if r is None:
            out["i37"][pid] = {"verdict": "cannot_judge", "reason": next(iter(skipped), None) or "no_posts",
                               "skipped_before_download": skipped}
            continue
        k, side = Counter(), Counter()
        for p in r["posts"]:
            if bad37["D"] is None and p["D"]:
                k[aggregate_i37([classify_shot(s, thr_d, calib["orb"]["D"])[0] for s in p["D"]])] += 1
            if bad37["R"] is None and p["R"]:
                side[aggregate_i37([classify_shot(s, thr_r, calib["orb"]["R"])[0] for s in p["R"]])] += 1
        compared = sum(v for key, v in k.items() if key != "missing_att")      # 缺了附件说不上的照样报数, 不进分母
        cut37 = calib["cut"].get((pid, "D"))        # 这个项目自己那一组过门槛的太多 (校准判的): 笔记截图这一类判不了
        if bad37["D"] or cut37:
            v, why, info = "cannot_judge", bad37["D"] or cut37, {"compared": 0}
        elif r["ended"] != "done":
            v, why, info = "cannot_judge", "incomplete", {"compared": compared}
        else:
            v, why, info = i37_verdict(k["exposed"], k["self_copy"], compared)
        out["i37"][pid] = {"counts": dict(k), "related_side_evidence": dict(side), "status": dict(r["status"]), **info,
                           "verdict": v, "reason": why}
    return out


# ════════════════════════════════════════════════════════════════════
# 入口
# ════════════════════════════════════════════════════════════════════
def _emit(rep: dict) -> None:
    sys.stdout.write(json.dumps(rep, ensure_ascii=True, indent=1) + "\n")
    sys.stdout.flush()


def _quiet_logs() -> None:
    for noisy in ("httpx", "httpcore", "urllib3", "supabase", "postgrest", "hpack", "requests"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def parse_projects(raw: str) -> Optional[list[str]]:
    raw = (raw or "").strip()
    if not raw:
        return []
    parts = raw.split(",")
    if len(parts) > 30 or not all(PROJECT_RE.fullmatch(p) for p in parts):
        return None
    return sorted(set(parts))


def main(argv: Optional[list[str]] = None, *, store: Any = None, download: Optional[Callable] = None,
         pair: Optional[Callable] = None, prepare_shot: Optional[Callable] = None, prepare_att: Optional[Callable] = None,
         check: Optional[Callable] = None, env=os.environ) -> int:
    ap = argparse.ArgumentParser(description="cover match (I-36 / I-37, D-187): counts only")
    ap.add_argument("--step", choices=("calibrate", "verdict"), required=True)
    ap.add_argument("--projects", default="")
    ap.add_argument("--max-posts", type=int, default=0)
    ap.add_argument("--calib", default=None)
    ap.add_argument("--max-minutes", type=float, default=DEFAULT_MAX_MINUTES)
    ap.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 2
    rep: dict = {"tool": "cover-match", "rev": 1, "step": args.step, "status": "ok"}
    projects = parse_projects(args.projects)
    if projects is None or not (0 <= args.max_posts <= 999) or not (1 <= args.workers <= 8) or not (0 < args.max_minutes <= 110):
        rep["status"] = "bad_arguments"
        _emit(rep)
        return 2
    calib = None
    if args.step == "verdict":
        calib, why, detail = parse_calib_line(args.calib)
        if calib is None:
            rep.update({"status": why, "calib_problem": detail,
                        "note": "nothing downloaded, nothing judged: copy the calib line from the calibrate Summary"})
            _emit(rep)
            return 0
        rep["calib"] = {"line": calib["line"], "projects": calib["projects"], "cap": calib["cap"],
                        "thresholds": {f"{c}.{t}": calib["thr"][(c, t)] for c in CLASSES for t in TIER_NAMES},
                        "orb": calib["orb"], "cut": {f"{p}.{c}": r for (p, c), r in sorted(calib["cut"].items())},
                        "single_hits": {f"{c}.{p}": f"{a}/{b}" for (c, p), (a, b) in sorted(calib["hits"].items())},
                        "single_all": {c: f"{a}/{b}" for c, (a, b) in calib["all"].items()}}
    elif args.calib:
        rep["calib_ignored"] = True
    rep["projects_requested"] = projects
    if LNKT in projects:
        rep["lnkt"] = "skipped_douyin"
    t0 = time.monotonic()
    _quiet_logs()
    try:
        if store is None:
            missing = [k for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "FEISHU_APP_ID", "FEISHU_APP_SECRET")
                       if not (env.get(k) or "").strip()]
            if missing:
                rep.update({"status": "missing_env", "missing": missing})
                _emit(rep)
                return 3
            from _common import get_supabase_client
            store = Store(get_supabase_client())
        sources = store.sources()
        scope = sorted({r.get("project_id") for r in sources if isinstance(r.get("project_id"), str)
                        and PROJECT_RE.fullmatch(r["project_id"])})
        want = [p for p in scope if (not projects or p in projects)]
        rep["not_found"] = [p for p in projects if p not in scope]
        notes = store.notes(want) if want else []
    except Exception as exc:  # noqa: BLE001 — 报错正文可能带地址 / 钥匙, 只留类名和状态码
        code = getattr(exc, "code", None)
        rep.update({"status": "db_error", "error": type(exc).__name__[:40],
                    "code": code if isinstance(code, str) and re.fullmatch(r"[A-Z0-9]{1,8}", code) else None})
        _emit(rep)
        return 3
    posts, info = build_posts(sources, notes, set(want) if projects else None)
    rep.update(info)
    rep["posts_in_scope"] = len(posts)
    if download is None:
        download = default_downloader()
    run = Run(posts=posts, download=download, workers=args.workers, deadline=t0 + args.max_minutes * 60,
              pair=pair, prepare_shot=prepare_shot, prepare_att=prepare_att, check=check)
    cap = args.max_posts
    if args.step == "calibrate":
        res = calibrate(run, min(MAX_SINGLE, cap) if cap else MAX_SINGLE)
    else:
        res = verdict(run, calib, min(MAX_MULTI, cap) if cap else MAX_MULTI, min(MAX_I37, cap) if cap else MAX_I37)
    rep.update(res)
    rep["downloads"] = dict(run.dl)
    rep["ended"] = "deadline" if run.hit_deadline else ("aborted" if run.abort else "done")
    rep["minutes"] = round((time.monotonic() - t0) / 60, 1)
    if run.abort:
        rep["status"] = "feishu_refused"
        rep.pop("calib_line", None)
        _emit(rep)
        return 4
    if res["selfcheck"]["status"] == "failed":
        rep["status"] = "selfcheck_failed"
        _emit(rep)
        return 5
    if not posts:
        rep["status"] = "nothing_to_do"
    _emit(rep)
    return 0


if __name__ == "__main__":
    sys.exit(main())
