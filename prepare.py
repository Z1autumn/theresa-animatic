"""可选步骤。用已安装的 gpt-anime-denoise 生成强力稿，供 composite.py 混合。"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", required=True, type=Path, help="本地的 gpt-anime-denoise 目录"
    )
    parser.add_argument("--assets", type=Path, default=Path("assets"))
    parser.add_argument("--only", help="只处理一张，传文件名如 tug.png")
    args = parser.parse_args()
    source = args.source.resolve()
    if not (source / "denoise.py").is_file():
        parser.error("找不到 denoise.py")
    inputs = sorted((args.assets / "raw").glob("*.png"))
    if args.only:
        inputs = [p for p in inputs if p.name == args.only]
    if not inputs:
        parser.error("没有找到待处理的 PNG")
    sys.path.insert(0, str(source))
    import denoise as d
    import torch

    device = "cpu"
    torch.set_num_threads(5)
    d.DOWN = 0.45
    if d.model_path("esrgan") is None:
        parser.error("请先用上游工具准备 RealESRGAN_x4plus_anime_6B 权重")
    model = d.load_model("esrgan", d.MODELS_DIR, device).to(
        memory_format=torch.channels_last
    )
    target = args.assets / "strong"
    target.mkdir(exist_ok=True)
    for path in inputs:
        out = target / path.name
        if out.exists():
            print("跳过已有文件", out)
            continue
        im, alpha, icc = d.open_image(path)
        with torch.inference_mode():
            sr = d.sr_at(model, im, device)
            result = d.to_img(d._l0_torch(d.to_arr(sr), 0.0018, 2.0, 1e5, device))
        if result.size != im.size:
            raise ValueError(f"输出尺寸变化 {path.name}")
        tmp = out.with_suffix(".png.part")
        d.save_png(result, tmp, alpha, icc)
        tmp.replace(out)
        print(out)


if __name__ == "__main__":
    main()
