"""从两套同尺寸画稿装配 14 个关键画面。所有帧号从 0 开始，区间左闭右开。"""

import functools
from math import cos, sin
from pathlib import Path

import cv2
import numpy as np

W, H, FPS, TOTAL = 1920, 1080, 30, 888
ROOT = Path("assets")
STRENGTH = 0.65
ASSETS = (
    "bag",
    "wait",
    "tug",
    "attitude",
    "choices",
    "dress",
    "faces",
    "chef",
    "dishes",
    "pat",
    "glove",
    "turn",
    "order",
)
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
    for fn in (native, cover, sprite, shape, plate):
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


def cel(n, j):
    if n in ("turn", "order"):
        return native(n)
    if n != "pat" or j not in (0, 3):
        raise ValueError((n, j))
    a = native("pat")
    h, w = a.shape[:2]
    return a[: h // 2 - 3, : w // 2 - 3] if j == 0 else a[h // 2 + 3 :, w // 2 + 3 :]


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


# Use an outside flood matte so the blank interiors of hair and white dresses
# occlude the drawings behind them. Only used to composite the video.
@functools.lru_cache(30)
def sprite(n, j=0):
    art = cel(n, j)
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
    if n != "turn":
        for a, edge in [(x, dark[:, :2]), (w - 1 - x, dark[:, -2:])]:
            if np.count_nonzero(edge):
                alpha *= smooth(a, 0, w * 0.055)
    return art, alpha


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


@functools.lru_cache(30)
def shape(n, j, h, tail, tilt):
    art, a = sprite(n, j)
    w = round(h * art.shape[1] / art.shape[0])
    v = cv2.resize(
        art,
        (w, h),
        interpolation=cv2.INTER_AREA if h < art.shape[0] else cv2.INTER_CUBIC,
    )
    mask = cv2.resize(a, (w, h), interpolation=cv2.INTER_LINEAR)
    if tail:
        mask *= 1.0 - smooth(np.arange(h, dtype="float32")[:, None], h - tail, h - 2)
    if tilt:
        t = cv2.getRotationMatrix2D((w / 2, h / 2), tilt, 1.0)
        t[:, 2] += 110
        v = cv2.warpAffine(
            v, t, (w + 220, h + 220), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)
        )
        mask = cv2.warpAffine(mask, t, (w + 220, h + 220), flags=cv2.INTER_LINEAR)
    return v, mask


def put(b, n, j, cx, top, h, opacity=1.0, tail=0, tilt=0):
    v, mask = shape(n, j, h, tail, tilt)
    blit(b, v, mask, cx - v.shape[1] / 2, top - (110 if tilt else 0), opacity)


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


def finish(b, heart=1.0):
    # The original cel's red cord at left joins the gloved hand on a single line.
    scale = 1.72
    hand = native("glove")[898:1440, 815:1086][:, ::-1].copy()
    w, h = round(hand.shape[1] * scale), round(hand.shape[0] * scale)
    a = cv2.resize(hand, (w, h), interpolation=cv2.INTER_CUBIC)
    top = round(678 - (1241 - 898) * scale)
    b[top : min(H, top + h), :w] = a[: min(H - top, h)]
    tall = 1332
    left = W - round(0.75 * tall)
    y0 = 8
    put(b, "turn", 0, left + (W - left) / 2, y0, tall)
    end = y0 + 702 * tall / 1448
    p = C(
        (w - 2, 678),
        (572, 714),
        (607, 636),
        (673, 636),
        (775, 636),
        (799, 602),
        (left + 1, end),
    )
    accent(b, p, 1.0, 2.9, (9, 6, 245))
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


@functools.lru_cache(1)
def cover():
    # The front cover layer only. Keep the original star ornaments, fingers,
    # surrounding typography and the other shot sharing this sheet.
    b = native("choices").copy()
    x, y = 1196, 465
    margin = np.array(
        [
            (1248, 480),
            (1271, 473),
            (1369, 470),
            (1371, 518),
            (1363, 549),
            (1366, 580),
            (1362, 590),
            (1355, 597),
            (1357, 606),
            (1356, 623),
            (1361, 636),
            (1356, 645),
            (1343, 649),
            (1339, 657),
            (1334, 660),
            (1314, 665),
            (1240, 664),
            (1235, 640),
            (1219, 635),
            (1199, 629),
            (1199, 597),
            (1213, 579),
            (1231, 566),
            (1244, 550),
            (1245, 517),
            (1239, 500),
            (1239, 483),
        ],
        np.int32,
    )
    stock = np.zeros((205, 182), np.uint8)
    cv2.fillPoly(stock, [margin - (x, y)], 255)
    matte = cv2.GaussianBlur(stock, (3, 3), 0.65).astype("float32") / 255.0
    label = np.full((205, 182, 3), (252, 252, 253), np.uint8)
    emblem = cv2.resize(native("chef"), (149, 186), interpolation=cv2.INTER_AREA)
    # Center printed art beneath MENU, with the ear tips clear of the M.
    label[13:199, 20:169] = np.minimum(label[13:199, 20:169], emblem)
    if np.any((matte[13:199, 20:169] < 0.98) & (emblem.min(2) < 190)):
        raise ValueError(
            "厨师图案超出封面可印区域。请增加图案四周的留白，或调整 cover() 中的印刷区域。"
        )
    blit(b, label, matte, x, y)
    return b


def portrait(name, side, cx, h, top=0, tail=0, falloff=0):
    a = cover() if name == "choices" else native(name)
    if side != 2:
        mid = {"bag": 777, "attitude": 790, "choices": 786}[name]
        a = a[:, :mid] if side == 0 else a[:, mid:]
    w = round(h * a.shape[1] / a.shape[0])
    frame = new()
    v = cv2.resize(
        a, (w, h), interpolation=cv2.INTER_AREA if h <= a.shape[0] else cv2.INTER_CUBIC
    )
    alpha = np.ones((h, w), "float32")
    if tail:
        alpha *= 1.0 - smooth(np.arange(h, dtype="float32")[:, None], h - tail, h - 3)
    if falloff:
        alpha *= 1.0 - smooth(
            np.arange(w, dtype="float32")[None, :], w - falloff, w - 2
        )
    blit(frame, v, alpha, cx - w / 2, top)
    return frame


def place(b, part, center, height, top):
    w = round(part.shape[1] * height / part.shape[0])
    v = cv2.resize(
        part,
        (w, height),
        interpolation=cv2.INTER_CUBIC if height > part.shape[0] else cv2.INTER_AREA,
    )
    x = center - w // 2
    b[top : min(H, top + height), x : x + w] = v[: H - top]


@functools.lru_cache(15)
def plate(index):
    if index == 0:
        return portrait("bag", 0, 905, 923, 15, 63)
    if index == 1:
        return portrait("wait", 2, 1094, 1194, 6, 0, 94)
    if index == 2:
        return cv2.resize(native("tug"), (W, H), interpolation=cv2.INTER_CUBIC)
    if index == 3:
        return portrait("attitude", 0, 938, 1118, 9)
    if index == 4:
        return portrait("choices", 0, 936, 1095, 0)
    if index == 5:
        b = new()
        place(b, native("dress")[:, 811:], 954, 872, 7)
        for x, y, z in ((672, 369, 19), (709, 328, 10), (1247, 512, 16)):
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
        return portrait("choices", 1, 916, 1098, 6)
    if index == 7:
        b = lighten(plate(6), 0.22)
        put(b, "order", 0, 1331, 14, 868, 1.0)
        return b
    if index == 8:
        return portrait("attitude", 1, 935, 954, 8, 98)
    if index in (9, 10):
        b = new()
        put(b, "pat", 0, 557, 20, 1180, 1 if index == 9 else 0.49)
        if index == 10:
            put(b, "pat", 3, 1490, 0, 1250, 1)
        return b
    if index == 11:
        b = new()
        place(b, native("faces")[:, :747], 950, 1152, 4)
        return b
    raise ValueError(index)


def art(n):
    if n < 72:
        return plate(0)
    if n < 135:
        return plate(1)
    if n < 171:
        return plate(2)
    if n < 202:
        return plate(3)
    if n < 234:
        return plate(4)
    if n < 279:
        return plate(5)
    if n < 499:
        b = plate(6).copy()
        for i, (st, decline) in enumerate(DISHES):
            if n >= st:
                course(b, i, n >= decline)
        return b
    if n < 602:
        return plate(7)
    if n < 642:
        return plate(9)
    if n < 684:
        return plate(10)
    if n < 745:
        return plate(11)
    if n < 804:
        return plate(8)
    if n < 826:
        return lighten(plate(8), 1.0 - 0.91 * smooth(n, 803, 817))
    b = new()
    finish(b, smooth(n, 851, 876))
    return b
