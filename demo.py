"""原创无声示例。每帧重新画纸兔、信封和一根按弧长显现的红线。"""

import math
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

W, H, FPS = 960, 540, 30
SS = 3  # 三倍画布抗锯齿
OUT = Path(__file__).resolve().parent / "out"
INK, EDGE, PAPER = (49, 44, 55), (125, 111, 119), (255, 253, 250)
FOLD, SHADE = (241, 236, 236), (220, 213, 219)
PINK, RED = (255, 210, 216), (207, 47, 74)


def ease(n, start, end):
    t = min(1, max(0, (n - start) / (end - start)))
    return t * t * (3 - 2 * t)


def bezier(start, *segments):
    """每段给出两个控制点和一个终点。"""
    t = np.linspace(0, 1, 80)[1:, None]
    u = 1 - t
    points = [np.array([start])]
    for a, b, c in segments:
        points.append(u**3 * start + 3 * u * u * t * a + 3 * u * t * t * b + t**3 * c)
        start = c
    return np.vstack(points)


def trace(points, amount):
    """用累计弧长定位笔尖，避免在曲率大的地方突然加速。"""
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    tip = amount * distance[-1]
    stop = np.searchsorted(distance, tip)
    return np.vstack((points[:stop], [np.interp(tip, distance, v) for v in points.T]))


class Pen:
    def __init__(self, page, origin=(0, 0), degrees=0):
        self.page = page
        self.origin = np.array(origin)
        a = math.radians(degrees)
        self.turn = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])

    def point(self, p):
        return np.asarray(p) @ self.turn + self.origin

    def line(self, points, color=INK, width=2.2, fill=None):
        pts = np.rint(self.point(points) * SS).astype(np.int32)
        if fill is not None:
            cv2.fillPoly(self.page, [pts], fill)
        if width:
            cv2.polylines(self.page, [pts], fill is not None, color, round(width * SS))

    def dot(self, p, r, color):
        cv2.circle(
            self.page, np.rint(self.point(p) * SS).astype(int), round(r * SS), color, -1
        )


def rabbit(page, n):
    # 身体绕脚尖稍稍前倾，红线跟随领结。
    bow = ease(n, 5, 16) - ease(n, 16, 29)
    p = Pen(page, (191, 383), 3.2 * bow)
    p.line([(-88, -68), (-111, -73), (-127, -51), (-105, -28), (-83, -37)], fill=FOLD)
    p.line([(-111, -73), (-105, -28)], EDGE, 1)
    p.line(
        [
            (-96, -46),
            (-69, -111),
            (-15, -141),
            (47, -104),
            (58, -28),
            (82, -9),
            (74, 0),
            (-52, 0),
        ],
        fill=PAPER,
    )
    p.line([(-68, -110), (-15, -139), (45, -104), (30, -48)], width=0, fill=SHADE)
    p.line([(-94, -46), (-69, -109), (-25, -63), (-51, -1)], width=0, fill=FOLD)
    p.line([(-69, -111), (-25, -63), (-52, 0), (1, -32), (22, 0)], EDGE, 1.35)
    p.line([(-52, 0), (-10, -62), (5, -23), (36, -10), (26, 0)], fill=FOLD)
    p.line([(-10, -62), (-13, -13), (-52, 0)], EDGE, 1)
    p.line([(42, -98), (33, -21), (53, -6)], EDGE, 1)
    p.line([(16, -80), (43, -101), (70, -44), (52, -36), (16, -57)], fill=PAPER)
    p.line([(17, -58), (52, -36), (43, -100)], EDGE, 1, FOLD)
    # 两只耳朵各留一条反折的淡粉色折缝。
    p.line([(7, -163), (-27, -285), (5, -263), (38, -175)], fill=FOLD)
    p.line([(-24, -280), (4, -262), (29, -186)], width=0, fill=PINK)
    p.line([(-16, -139), (-97, -255), (-54, -242), (17, -181), (15, -149)], fill=PAPER)
    p.line([(-94, -253), (-54, -241), (12, -179)], width=0, fill=PINK)
    p.line([(-94, -253), (-11, -196), (9, -150)], EDGE, 1.15)
    p.line(
        [
            (-21, -168),
            (20, -192),
            (68, -181),
            (98, -132),
            (76, -103),
            (24, -91),
            (-13, -111),
        ],
        fill=PAPER,
    )
    p.line([(-20, -167), (24, -92), (-12, -111)], width=0, fill=SHADE)
    p.line([(-21, -168), (24, -91)], EDGE, 1.2)
    p.line([(68, -181), (92, -134), (70, -105)], width=0, fill=FOLD)
    p.line([(90, -134), (97, -132), (92, -126)], fill=INK)
    if 16 <= n < 20 or 78 <= n < 82:
        p.line([(48, -135), (54, -140), (59, -136)], width=3)
    else:
        p.dot((54, -139), 5.5, INK)
        p.dot((55, -141), 1.6, PAPER)
    for x in (34, 40, 46):
        p.line([(x, -128), (x - 4, -121)], (236, 148, 157), 2.5)
    p.line([(-13, -110), (27, -88), (54, -96)], RED, 4)
    p.line(
        bezier(
            (30, -89),
            ((-4, -124), (-16, -82), (30, -89)),
            ((52, -126), (74, -97), (30, -89)),
        ),
        RED,
        2.9,
    )
    p.line(bezier((30, -89), ((12, -79), (24, -66), (3, -62))), RED, 2.7)
    p.dot((30, -89), 4.3, RED)
    return p.point((30, -89))


def letter(page, n):
    # 收信时，信封被线轻轻拽住，随后回弹。
    tug = ease(n, 30, 41) - ease(n, 41, 56)
    lift = ease(n, 73, 81) - ease(n, 81, 97)
    p = Pen(page, (762 - 26 * tug, 260 + 22 * tug - 14 * lift), 11 - 8 * tug + 4 * lift)
    p.line([(-114, -72), (114, -72), (114, 72), (-114, 72)], width=2.7, fill=SHADE)
    p.line([(-113, -70), (-22, -3), (-113, 70)], width=0, fill=FOLD)
    p.line([(-113, 71), (-9, -16), (12, -16), (113, 71)], EDGE, 1.7, PAPER)
    p.line([(-113, -71), (113, -71), (0, 13)], fill=PAPER)
    p.line([(-104, -70), (0, 5), (104, -70)], (233, 142, 156), 1.4)
    for x in range(-100, 104, 10):
        p.line([(x, 62), (x + 5, 62)], EDGE, 1.2)
    p.dot((0, 7), 18.5, INK)
    p.dot((0, 7), 16.5, RED)
    p.line([(0, 0), (4, 7), (0, 14), (-4, 7)], width=0, fill=PAPER)
    return p.point((-17, 7))


def frame(n):
    page = np.full((SS * H, SS * W, 3), 255, np.uint8)
    cv2.ellipse(page, (185 * SS, 385 * SS), (104 * SS, 6 * SS), 0, 0, 360, FOLD, -1)
    left = rabbit(page, n)
    right = letter(page, n)
    ink = Pen(page)
    knot = (483, 307)
    cord = bezier(
        left,
        ((329, 292), (315, 420), (400, 369)),
        ((428, 352), (453, 321), knot),
        ((566, 264), (627, 393), right),
    )
    if n > 8:
        ink.line(trace(cord, ease(n, 8, 37)), RED, 3.4)

    # 取原片第 800 帧为示例起点，保留第 851 至 876 帧的心形笔画。
    amount = ease(n + 800, 851, 876)
    if amount:
        heart = bezier(
            knot,
            ((463, 280), (381, 242), (416, 202)),
            ((434, 182), (469, 191), (479, 225)),
            ((493, 174), (559, 173), (556, 220)),
            ((554, 255), (501, 289), knot),
        )
        ink.line(trace(heart, amount), RED, 4)
    for x, y, size, delay in [(387, 192, 10, 0), (551, 156, 15, 3), (583, 188, 7, 7)]:
        t = n - delay
        s = size * (ease(t, 73, 81) - 0.5 * ease(t, 81, 93))
        if s > 1:
            rays = np.array(
                [
                    (0, -1.3),
                    (0.24, -0.23),
                    (1, 0),
                    (0.24, 0.23),
                    (0, 1.3),
                    (-0.24, 0.23),
                    (-1, 0),
                    (-0.24, -0.23),
                ]
            )
            ink.line(rays * s + [x, y], width=0, fill=RED)
    return cv2.resize(page, (W, H), interpolation=cv2.INTER_AREA)


def ffmpeg_exe():
    if os.getenv("FFMPEG_EXE"):
        return os.environ["FFMPEG_EXE"]
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def main():
    OUT.mkdir(exist_ok=True)
    cmd = [
        ffmpeg_exe(),
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-tune",
        "animation",
        "-crf",
        "14",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(OUT / "demo.mp4"),
    ]
    preview = []
    palette = Image.fromarray(frame(90)).quantize(96)
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for n in range(4 * FPS):
            rgb = frame(n)
            proc.stdin.write(rgb.tobytes())
            if n % 2 == 0:
                small = cv2.resize(rgb, (640, 360), interpolation=cv2.INTER_AREA)
                preview.append(
                    Image.fromarray(small).quantize(palette=palette, dither=0)
                )
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg 编码失败")
    preview[0].save(
        OUT / "heart.gif",
        save_all=True,
        append_images=preview[1:],
        duration=[70, 60, 70] * 20,
        loop=0,
        optimize=True,
    )
    print("out/demo.mp4  ·  out/heart.gif")


if __name__ == "__main__":
    main()
