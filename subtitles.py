"""30 fps 双语字幕。SRT 只提供文字，画面和字幕共用下列半开帧区间。"""

import math
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30
CUES = [
    (8, 72),
    (72, 135),
    (135, 171),
    (171, 202),
    (206, 253),
    (253, 279),
    (279, 356),
    (356, 423),
    (423, 499),
    (499, 551),
    (551, 602),
    (602, 642),
    (642, 684),
    (684, 745),
    (745, 804),
    (826, 868),
]


def _stamp(frame):
    seconds, ms = divmod(round(frame * 1000 / FPS), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def write_template(path):
    """写出双语占位模板。保留已有的非空文件，避免覆盖用户填写的文字。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size:
        raise FileExistsError(f"字幕文件已有内容，请换一个路径：{path}")
    blocks = [
        f"{i}\n{_stamp(a)} --> {_stamp(b)}\n日本語 {i:02}\n中文 {i:02}\n\n"
        for i, (a, b) in enumerate(CUES, 1)
    ]
    path.write_text("".join(blocks), encoding="utf-8-sig")


def _frame(stamp, i):
    match = re.fullmatch(r"(\d{2}):([0-5]\d):([0-5]\d),(\d{3})", stamp)
    if not match:
        raise ValueError(f"第 {i} 条时间码格式应为 HH:MM:SS,mmm")
    h, m, s, ms = map(int, match.groups())
    return (3600 * h + 60 * m + s) * FPS + round(ms * FPS / 1000)


def _read(path):
    text = Path(path).read_text(encoding="utf-8-sig").strip()
    blocks = re.split(r"\n[ \t]*\n(?:[ \t]*\n)*", text) if text else []
    if len(blocks) != len(CUES):
        raise ValueError(f"SRT 应有 {len(CUES)} 条字幕，读到 {len(blocks)} 条")
    pairs = []
    for i, (block, (a, b)) in enumerate(zip(blocks, CUES), 1):
        rows = [line.strip() for line in block.splitlines()]
        if len(rows) != 4 or rows[0] != str(i) or not all(rows[2:]):
            raise ValueError(f"第 {i} 条应依次填写编号、时间码、日文和中文")
        stamps = re.split(r"\s*-->\s*", rows[1])
        if len(stamps) != 2 or any(
            abs(_frame(s, i) - n) > 1 for s, n in zip(stamps, (a, b))
        ):
            raise ValueError(f"第 {i} 条时间应为 {_stamp(a)} --> {_stamp(b)}")
        pairs.append((rows[2], rows[3]))
    return pairs


def _label(i, jp, zh, ja_font, zh_font):
    # 在 3 倍画布上按可见字框居中，缩小时保留描边和笔锋。
    scale = 3
    longest = max(zh_font.getlength(zh), ja_font.getlength(jp))
    width = math.ceil(longest / scale / 2) * 2 + 65
    if width >= 1510:
        raise ValueError(f"第 {i + 1} 条字幕太长，请缩短文字")
    img = Image.new("RGBA", (width * scale, 157 * scale), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    zh_color = (151, 49, 67) if i == len(CUES) - 1 else (44, 36, 42)
    for text, font, y, stroke, color in (
        (jp, ja_font, 41, 4, (77, 66, 70)),
        (zh, zh_font, 104, 5, zh_color),
    ):
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
        xy = (
            round((width * scale - left - right) / 2),
            round(y * scale - (top + bottom) / 2),
        )
        draw.text(
            xy,
            text,
            font=font,
            fill=color + (255,),
            stroke_width=stroke * scale,
            stroke_fill=(255, 255, 255, 255),
        )
    rgba = np.asarray(img.resize((width, 157), Image.Resampling.LANCZOS))
    return np.ascontiguousarray(rgba[:, :, [2, 1, 0, 3]])


class Captions:
    """接受 SRT、日文字体和中文字体三个文件路径。"""

    def __init__(self, srt_path, ja_font, zh_font):
        pairs = _read(srt_path)
        ja = ImageFont.truetype(str(ja_font), 38 * 3)
        zh = ImageFont.truetype(str(zh_font), 49 * 3)
        try:
            variants = zh.get_variation_names()
        except OSError:  # 静态字体直接使用当前字重。
            variants = []
        if b"Bold" in variants:
            zh.set_variation_by_name("Bold")
        self.labels = [_label(i, jp, cn, ja, zh) for i, (jp, cn) in enumerate(pairs)]
        y = np.arange(817, 1080, dtype="float32")
        q = np.clip((y - 817.0) / 116, 0, 1)
        self.wash = (0.68 * q * q * (3.0 - 2 * q))[:, None, None]

    def paint(self, bgr, n):
        """在 1920×1080 的 uint8 BGR 帧上原地叠字。帧号从 0 开始。"""
        if bgr.shape != (1080, 1920, 3) or bgr.dtype != np.uint8:
            raise ValueError("字幕需要 1920×1080 的 uint8 BGR 画面")
        i = next((k for k, (a, b) in enumerate(CUES) if a <= n < b), -1)
        # 递包、牵衣、握拳和片尾保留底部细节。其余镜头在台词间隙也保留渐变。
        if n < 826 and i not in (0, 2, 14):
            bottom = bgr[817:]
            bottom[:] = np.rint(bottom + (255.0 - bottom) * self.wash).astype("uint8")
        if i < 0:
            return
        layer = self.labels[i]
        x = (bgr.shape[1] - layer.shape[1]) // 2
        region = bgr[879:1036, x : x + layer.shape[1]]
        alpha = layer[:, :, 3:].astype("float32") / 255.0
        region[:] = (
            np.rint((1 - alpha) * region + alpha * layer[:, :, :3])
            .clip(0, 255)
            .astype("uint8")
        )
