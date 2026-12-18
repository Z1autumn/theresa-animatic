"""可复用的手书导出入口。输入素材与输出文件均留在本地。"""

import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2

import composite as c
from demo import ffmpeg_exe
from subtitles import CUES, Captions, write_template


def cover(path):
    """白底无字封面来自一张完整画稿。先在原尺寸混合，再缩为 16:9。"""
    path.parent.mkdir(exist_ok=True, parents=True)
    cmd = [ffmpeg_exe(), "-v", "error", "-y"]
    if c.STRENGTH:
        cmd.extend(["-i", str(c.ROOT / "strong" / "jacket.png")])
    cmd.extend(["-i", str(c.ROOT / "raw" / "jacket.png")])
    layers = (
        "[0:v]format=gbrp[a];[1:v]format=gbrp[b];"
        f"[a][b]blend=all_mode=normal:all_opacity={c.STRENGTH},"
        if c.STRENGTH
        else "[0:v]format=gbrp,"
    )
    with TemporaryDirectory(dir=path.parent) as tmp:
        jpg = Path(tmp) / "cover.jpg"
        cmd.extend(
            [
                "-filter_complex",
                layers + "scale=1600:900:flags=lanczos,format=yuvj444p",
                "-frames:v",
                "1",
                "-q:v",
                "1",
                "-update",
                "1",
                str(jpg),
            ]
        )
        subprocess.run(cmd, check=True)
        if c.read(jpg).shape != (900, 1600, 3):
            raise RuntimeError("封面尺寸校验未通过")
        jpg.replace(path)
    print(path)


def frames(captions=None):
    """同一幅画重复曝光。只有图层、字幕或红心笔画变化时才重新合成。"""
    changes = set(c.CHANGES)
    if captions:
        changes.update(t for span in CUES for t in span)
    for n in range(c.TOTAL):
        if n in changes:
            img = c.art(n)
            if captions:
                img = img.copy()
                captions.paint(img, n)
            buf = img.tobytes()
        yield buf


def encode(path, audio=None, captions=None, audio_language=None, poster=None):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".part.mp4")
    cmd = [
        ffmpeg_exe(),
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{c.W}x{c.H}",
        "-r",
        str(c.FPS),
        "-i",
        "pipe:0",
    ]
    if audio:
        if not audio.is_file():
            raise FileNotFoundError(audio)
        cmd += ["-i", str(audio)]
    if poster:
        if not poster.is_file():
            raise FileNotFoundError(poster)
        with poster.open("rb") as fh:
            if fh.read(3) != b"\xff\xd8\xff":
                raise ValueError(f"请使用 JPEG 封面：{poster}")
        cmd += ["-f", "image2", "-pattern_type", "none", "-i", str(poster)]
    cmd += ["-map", "0:v:0"]
    if audio:
        cmd += ["-map", "1:a:0", "-c:a", "copy"]
    if poster:
        # 封面按原样写入 MP4 的封面字段，不占用正片的帧。
        cmd += [
            "-map",
            "2:v:0" if audio else "1:v:0",
            "-c:v:1",
            "copy",
            "-disposition:v:1",
            "attached_pic",
        ]
    cmd += [
        "-filter:v:0",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v:0",
        "libx264",
        "-preset:v:0",
        "slow",
        "-tune:v:0",
        "animation",
        "-threads:v:0",
        "4",
        "-crf:v:0",
        "11",
        "-profile:v:0",
        "high",
        "-level:v:0",
        "4.1",
        "-refs:v:0",
        "4",
        "-bf:v:0",
        "3",
        "-g:v:0",
        "90",
        "-force_key_frames:v:0",
        ",".join(f"{n / c.FPS:.6f}" for n in sorted(set(c.CUTS) | {356, 423})),
        "-colorspace:v:0",
        "bt709",
        "-color_primaries:v:0",
        "bt709",
        "-color_trc:v:0",
        "bt709",
        "-map_metadata",
        "-1",
        "-metadata",
        "title=麻烦女友 · 特蕾西娅手书",
    ]
    if audio and audio_language:
        cmd += ["-metadata:s:a:0", f"language={audio_language}"]
    cmd += ["-movflags", "+faststart", str(tmp)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, bufsize=2**23) as proc:
        for data in frames(captions):
            proc.stdin.write(data)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg 编码失败，请检查音频和编码器")
    check = cv2.VideoCapture(str(tmp))
    try:
        if not check.isOpened() or [round(check.get(k)) for k in (3, 4, 5, 7)] != [
            c.W,
            c.H,
            c.FPS,
            c.TOTAL,
        ]:
            raise RuntimeError("导出校验未通过")
    finally:
        check.release()
    tmp.replace(path)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("task", choices=("template", "boards", "film", "still", "cover"))
    ap.add_argument("--assets", type=Path, default=Path("assets"))
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument(
        "--strength", type=float, default=0.65, help="强力档权重。设为 0 可只用原稿"
    )
    ap.add_argument("--audio", type=Path, help="与剪辑对齐的 AAC/M4A，省略时为无声")
    ap.add_argument("--audio-language", help="音轨的三字母语言代码，如日语 jpn")
    posters = ap.add_mutually_exclusive_group()
    posters.add_argument(
        "--cover",
        type=Path,
        help="嵌入指定 JPEG，默认使用素材目录下的 cover.jpg（若存在）",
    )
    posters.add_argument("--no-cover", action="store_true", help="导出不带封面的 MP4")
    ap.add_argument("--srt", type=Path)
    ap.add_argument("--ja-font", type=Path)
    ap.add_argument("--zh-font", type=Path)
    ap.add_argument("--frame", type=int, default=882)
    a = ap.parse_args()
    if a.task == "template":
        write_template(a.out / "template.srt")
        return
    c.configure(a.assets, a.strength)
    if a.task == "cover":
        cover(a.out / "cover.jpg")
        return
    if not 0 <= a.frame < c.TOTAL:
        ap.error("帧号需在 0 到 887 之间")
    if any((a.srt, a.ja_font, a.zh_font)) and not all((a.srt, a.ja_font, a.zh_font)):
        ap.error("双语版需要同时指定 --srt、--ja-font、--zh-font")
    sub = Captions(a.srt, a.ja_font, a.zh_font) if a.srt else None
    a.out.mkdir(exist_ok=True, parents=True)
    if a.task == "film":
        poster = a.cover
        default = a.assets / "cover.jpg"
        if not a.no_cover and poster is None and default.is_file():
            poster = default
        if a.audio_language is not None and (
            not a.audio
            or len(a.audio_language) != 3
            or not a.audio_language.isascii()
            or not a.audio_language.isalpha()
        ):
            ap.error("--audio-language 需要音轨和三字母语言代码")
        encode(
            a.out / ("bilingual.mp4" if sub else "clean.mp4"),
            a.audio,
            sub,
            a.audio_language.lower() if a.audio_language else None,
            poster,
        )
        return
    points = c.BOARDS if a.task == "boards" else [(a.frame, "still")]
    for n, label in points:
        img = c.art(n).copy()
        if sub:
            sub.paint(img, n)
        path = a.out / f"{n:03d}-{label}.png"
        cv2.imencode(".png", img)[1].tofile(str(path))
        print(path)


if __name__ == "__main__":
    main()
