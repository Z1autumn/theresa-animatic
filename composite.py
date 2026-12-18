"""从两套同尺寸画稿装配 14 个关键画面。所有帧号从 0 开始，区间左闭右开。"""

import functools
from bisect import bisect_right
from math import cos, sin
from pathlib import Path

import cv2
import numpy as np

W, H, FPS, TOTAL = 1920, 1080, 30, 888
ROOT = Path("assets")
STRENGTH = 0.65
# 切分列是右侧画面的第一列。其余三张画稿按整幅或局部使用。
SPLITS = {"intro": 710, "wink": 768, "dress": 811, "menu": 768, "pat": 768, "end": 738}
ASSETS = (*SPLITS, "tug", "dishes", "glove")
BOARDS = [
    (48, "帮我拿包"),
    (97, "走慢一点"),
    (150, "牵住后衣摆"),
    (183, "女士优先"),
    (220, "看中裙子"),
    (265, "试穿"),
    (315, "看菜单"),
    (490, "四个都不想吃"),
    (532, "马肉刺身"),
    (629, "当大人看"),
    (659, "摸摸头"),
    (713, "我很任性吗"),
    (779, "假装生气"),
    (882, "红线回眸"),
]
DISHES = [(356, 376), (394, 408), (423, 437), (461, 478)]
CUTS = (0, 72, 135, 171, 202, 234, 279, 499, 602, 642, 684, 745, 826)
CHANGES = (
    set(CUTS)
    | {t for item in DISHES for t in item}
    | set(range(804, 818))
    | set(range(851, 877))
)


def configure(root, strength=0.65):
    global ROOT, STRENGTH
    if not 0 <= strength <= 1:
        raise ValueError("strength 必须在 0 到 1 之间")
    ROOT, STRENGTH = Path(root), strength
    for fn in (native, plate):
        fn.cache_clear()


def read(path):
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"缺少 {p}，素材格式见 docs/画稿布局.md")
    a = cv2.imdecode(np.fromfile(p, "uint8"), cv2.IMREAD_COLOR)
    if a is None:
        raise ValueError(f"图片无法识别 {p}")
    return a


def mix(raw, strong, weight=0.65):
    if raw.shape != strong.shape:
        raise ValueError("原稿与强力档尺寸不一致")
    return cv2.addWeighted(strong, weight, raw, 1 - weight, 0)


@functools.lru_cache(15)
def native(name):
    a = read(ROOT / "raw" / (name + ".png"))
    if not STRENGTH:
        return a
    return mix(a, read(ROOT / "strong" / (name + ".png")), STRENGTH)


def part(name, side):
    """从一张双幅稿取出一个动作，0 表示左，1 表示右。"""
    if side not in (0, 1):
        raise ValueError("画稿分区只接受 0 或 1")
    a = native(name)
    cut = SPLITS[name]
    if cut >= a.shape[1]:
        raise ValueError(f"{name}.png 宽度不足，请核对 SPLITS 中的切分列")
    return a[:, :cut] if side == 0 else a[:, cut:]


_u = np.linspace(0.0, 1.0, 49)[:, None]
_B = np.hstack(((1 - _u) ** 3, 3 * _u * (1 - _u) ** 2, 3 * _u**2 * (1 - _u), _u**3))


def _curve(*points):
    """Consecutive cubics with a common end point."""
    pts = np.asarray(points, dtype=np.float64)
    return np.vstack(
        [pts[:1]] + [_B[1:] @ pts[i : i + 4] for i in range(0, len(pts) - 1, 3)]
    )


_STAR = np.array(
    [
        (0, -1),
        (0.15, -0.23),
        (0.72, 0),
        (0.15, 0.20),
        (0, 1),
        (-0.15, 0.20),
        (-0.72, 0),
        (-0.15, -0.23),
    ]
)


def _shape(frame, xy, parts, angle, scale, alpha):
    x, y = xy
    m = int(max(scale)) + 4
    x0, y0 = max(0, int(x) - m), max(0, int(y) - m)
    roi = frame[y0 : int(y) + m + 1, x0 : int(x) + m + 1]
    if not roi.size or alpha < 0.01:
        return
    layer = roi.copy()
    c, s = cos(angle), sin(angle)
    mat = np.array([[c, s], [-s, c]])
    for points, col in parts:
        q = (points * scale) @ mat + (x - x0, y - y0)
        cv2.fillPoly(layer, [np.rint(q * 16).astype(np.int32)], col, cv2.LINE_AA, 4)
    cv2.addWeighted(layer, alpha, roi, 1.0 - alpha, 0.0, dst=roi)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def new():
    return np.full((H, W, 3), 255, np.uint8)


def outside_mask(art):
    """叠放点菜稿时只去掉画面外部的白底，保留白色的头发与纸张。"""
    h, w = art.shape[:2]
    x = np.broadcast_to(np.arange(w, dtype=np.float32), (h, w))
    dark = (np.min(art, axis=2) < 218).astype("uint8") * 255
    k = 2 * round(h / 300) + 1
    blocked = cv2.morphologyEx(
        dark, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    )
    # Join cropped lower contours along the edge of the exposure.
    for side in (blocked, blocked.T, blocked[:, ::-1].T):
        ids = np.where(side[-6:].max(axis=0) > 100)[0]
        if len(ids) > 1:
            side[-1, ids.min() : ids.max() + 1] = 255
    flood = cv2.copyMakeBorder(blocked, 3, 3, 3, 3, cv2.BORDER_CONSTANT, value=0)
    cv2.floodFill(flood, None, (0, 0), 120)
    matte = ((flood[3:-3, 3:-3] != 120) * 255).astype("uint8")
    matte = cv2.dilate(matte, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    alpha = cv2.GaussianBlur(matte, (5, 5), 0.95).astype("float32") / 255.0
    for a, edge in [(x, dark[:, :2]), (w - 1 - x, dark[:, -2:])]:
        if np.count_nonzero(edge):
            alpha *= smooth(a, 0, w * 0.055)
    return alpha


def blit(dst, art, alpha, left, top, opacity=1):
    left, top = round(left), round(top)
    h, w = art.shape[:2]
    x0 = max(0, left)
    y0 = max(0, top)
    x1 = min(W, left + w)
    y1 = min(H, top + h)
    if x0 >= x1 or y0 >= y1:
        return
    region = dst[y0:y1, x0:x1]
    mask = np.s_[y0 - top : y1 - top, x0 - left : x1 - left]
    a = alpha[mask][:, :, None] * np.float32(opacity)
    region[:] = (
        np.rint(region + (art[mask].astype("float32") - region) * a)
        .clip(0, 255)
        .astype("uint8")
    )


def portrait(name, side, cx, h, top=0, tail=0, falloff=0, *, frame=None, cutout=False):
    """按高度等比缩放。cx 为中心横坐标，传 None 时贴紧画布右沿。"""
    a = part(name, side)
    w = round(h * a.shape[1] / a.shape[0])
    if frame is None:
        frame = new()
    v = cv2.resize(
        a, (w, h), interpolation=cv2.INTER_AREA if h <= a.shape[0] else cv2.INTER_CUBIC
    )
    alpha = (
        cv2.resize(outside_mask(a), (w, h)) if cutout else np.ones((h, w), "float32")
    )
    if tail:
        bottom = h - (2 if cutout else 3)
        alpha *= 1.0 - smooth(np.arange(h, dtype="float32")[:, None], h - tail, bottom)
    if falloff:
        alpha *= 1.0 - smooth(
            np.arange(w, dtype="float32")[None, :], w - falloff, w - 2
        )
    blit(frame, v, alpha, W - w if cx is None else cx - w / 2, top)
    return frame


def lighten(bg, amount):
    return cv2.addWeighted(bg, amount, bg, 0.0, 255 * (1 - amount))


def accent(b, points, amt=1.0, w=3.7, color=(86, 60, 184), coverage=1.0):
    if coverage <= 0.0001:
        return
    distance = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    end = coverage * distance[-1]
    unit = np.linspace(0, end, max(5, int(end)))
    loc = np.c_[
        np.interp(unit, distance, points[:, 0]), np.interp(unit, distance, points[:, 1])
    ]
    x, y = np.maximum(0, np.floor(loc.min(0)).astype(int) - 10)
    r, d = np.minimum([W, H], np.ceil(loc.max(0)).astype(int) + 11)
    if r <= x or d <= y:
        return
    ms = np.zeros(((d - y) * 3, (r - x) * 3), np.uint8)
    cv2.polylines(
        ms,
        [np.rint((loc - [x, y]) * 3).astype("int32")],
        False,
        255,
        round(w * 3),
        cv2.LINE_AA,
    )
    q = cv2.resize(ms, (r - x, d - y), interpolation=cv2.INTER_AREA).astype("float32")[
        :, :, None
    ] * (amt / 255.0)
    v = b[y:d, x:r]
    v[:] = (
        np.rint(v + q * (np.asarray(color, np.float32) - v))
        .clip(0, 255)
        .astype("uint8")
    )


C = _curve


def course(b, j, refuse=True, opacity=1.0):
    # Isolated details from the four rejected choices on the original sheet.
    raw = native("dishes")
    x0, y0, x1, y1, poly, cx, cy, h = [
        (
            5,
            26,
            171,
            247,
            [
                (0, 0),
                (167, 0),
                (167, 100),
                (151, 139),
                (139, 168),
                (123, 202),
                (112, 220),
                (0, 220),
            ],
            260,
            278,
            242,
        ),
        (
            911,
            49,
            1081,
            225,
            [(0, 0), (170, 0), (170, 176), (54, 176), (7, 102)],
            479,
            550,
            205,
        ),
        (
            2,
            751,
            155,
            971,
            [(0, 0), (153, 0), (153, 153), (85, 219), (0, 219)],
            1371,
            539,
            221,
        ),
        (
            914,
            773,
            1085,
            954,
            [(0, 0), (171, 0), (171, 181), (44, 181), (0, 116)],
            1634,
            265,
            213,
        ),
    ][j]
    a = raw[y0:y1, x0:x1]
    m = cv2.fillPoly(np.zeros(a.shape[:2], np.uint8), [np.array(poly, np.int32)], 255)
    target = (round(h * a.shape[1] / a.shape[0]), h)
    v = cv2.resize(a, target, interpolation=cv2.INTER_CUBIC)
    mask = cv2.resize(m, target).astype("float32") / 255.0
    edge = cv2.distanceTransform((mask > 0.99).astype("uint8"), cv2.DIST_L2, 3)
    mask *= smooth(edge, 0, 5)
    blit(b, v, mask, cx - target[0] / 2, cy - h / 2, opacity)
    if refuse:
        x, y = cx + target[0] * 0.39, cy + h * 0.36
        accent(
            b,
            C((x - 18, y - 18), (x - 10, y - 6), (x + 5, y + 3), (x + 17, y + 21)),
            opacity,
            5.0,
        )
        accent(
            b,
            C((x + 21, y - 17), (x + 7, y - 11), (x - 9, y + 11), (x - 22, y + 20)),
            opacity,
            5.0,
        )


def finish():
    """把手套上的线接到回眸原画的红色线头，心形按帧另画。"""
    b = portrait("end", 1, None, 1325, 8)
    scale = 1.72
    hand = native("glove")[898:1440, 815:1086][:, ::-1].copy()
    if hand.shape[:2] != (542, 271):
        raise ValueError("glove.png 无法截取完整手套，请核对画稿尺寸")
    w, h = round(hand.shape[1] * scale), round(hand.shape[0] * scale)
    top = round(678 - (1241 - 898) * scale)
    b[top : top + h, :w] = cv2.resize(hand, (w, h), interpolation=cv2.INTER_CUBIC)

    # 只找右侧原稿最先出现的一段红线，取相邻几列的中位数以减小锯齿的影响。
    blue, green, red = cv2.split(b[:, 800:])
    yy, xx = np.where((red > 172) & (green < 117) & (blue < 117))
    if not xx.size:
        raise ValueError("end.png 右半幅未找到红线，请检查线头的颜色和位置")
    x = 800 + int(xx.min()) + 4
    y = round(float(np.median(yy[xx < xx.min() + 9])))
    p = C(
        (w - 2, 678),
        (572, 714),
        (607, 636),
        (673, 636),
        (775, 636),
        (x - 98, y + 14),
        (x + 2, y),
    )
    accent(b, p, 1.0, 2.9, (9, 6, 245))
    return b


def draw_heart(b, heart):
    hpath = C(
        (671, 636),
        (650, 611),
        (605, 578),
        (632, 560),
        (648, 550),
        (664, 557),
        (673, 579),
        (683, 547),
        (720, 547),
        (716, 574),
        (713, 596),
        (690, 620),
        (671, 636),
    )
    accent(b, hpath, 0.99, 2.9, (9, 6, 245), heart)


@functools.lru_cache(15)
def plate(index):
    if index == 0:
        return portrait("intro", 0, 905, 927, 13, 53)
    if index == 1:
        return portrait("intro", 1, 1070, 1165, 6, 0, 90)
    if index == 2:
        return cv2.resize(native("tug"), (W, H), interpolation=cv2.INTER_CUBIC)
    if index == 3:
        return portrait("wink", 0, 938, 1118, 9)
    if index == 4:
        return portrait("dress", 0, 598, 1095)
    if index == 5:
        b = portrait("dress", 1, 1400, 1052, 14, frame=lighten(plate(4), 0.42))
        for x, y, z in ((1062, 428, 19), (1104, 381, 10), (1754, 582, 16)):
            _shape(
                b,
                (x, y),
                ((_STAR, (131, 107, 217)), (_STAR * 0.44, (245, 251, 255))),
                0.0,
                (z * 0.70, z),
                0.92,
            )
        return b
    if index == 6:
        return portrait("menu", 0, 920, 1098, 6)
    if index == 7:
        return portrait(
            "menu",
            1,
            1331,
            868,
            14,
            tail=18,
            frame=lighten(plate(6), 0.22),
            cutout=True,
        )
    if index == 8:
        return portrait("pat", 0, 549, 1115, 16)
    if index == 9:
        return portrait("pat", 1, None, 1204, frame=lighten(plate(8), 0.49))
    if index == 10:
        return portrait("end", 0, 982, 1152, 4)
    if index == 11:
        return portrait("wink", 1, 932, 856, 10, 16)
    if index == 12:
        return finish()
    raise ValueError(index)


def art(n):
    if not 0 <= n < TOTAL:
        raise ValueError(f"帧号需在 0 到 {TOTAL - 1} 之间")
    index = bisect_right(CUTS, n) - 1
    base = plate(index)
    if index == 6:
        b = base.copy()
        for i, (st, decline) in enumerate(DISHES):
            if n >= st:
                course(b, i, n >= decline)
        return b
    if index == 11 and n >= 804:
        return lighten(base, 1.0 - 0.91 * smooth(n, 803, 817))
    if index == 12:
        b = base.copy()
        draw_heart(b, smooth(n, 851, 876))
        return b
    return base
