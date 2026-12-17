# 博士，走慢点 · 特蕾西娅的《無形有形》

她先伸手喊人，再捏住博士的衣摆，最后竖起一根手指讲道理。这三句话只用三张画。这里公开这支《明日方舟》同人手书的剪辑代码，以及决定在哪里换画、哪里留白的过程。

![纸兔给你寄一颗心。随仓库提供的独立示例](docs/heart.gif)

**29.6 秒 · 14 张主分镜 · 16 条双语字幕 · 888 帧**。上面的纸兔是独立演示，沿用了正片从第 851 帧到第 876 帧的画心节奏。打开 [制作笔记](docs/制作笔记.md) 可以看到牵衣、试裙、假生气和菜单返工的具体取舍。

## 先看纸兔

可以[直接下载本项目](https://github.com/Z1autumn/theresa-animatic/archive/refs/heads/main.zip)，也可以用 Git 克隆仓库。

```sh
git clone https://github.com/Z1autumn/theresa-animatic.git
cd theresa-animatic
```

准备 Python 3.10 或以上版本。建议在虚拟环境内运行。在解压或克隆得到的项目根目录执行以下命令。

```sh
python -m pip install -r requirements.txt
npm run demo
```

打开 `out/demo.mp4` 或 `out/heart.gif`。这是用代码绘制的 4 秒无声短片，960 × 540、30 fps，无需歌曲、角色原画、字体或 API 密钥。没有 npm 时直接运行 `python demo.py`，其余命令同样可以直接用 Python。FFmpeg 默认由 imageio-ffmpeg 提供，也可用 `FFMPEG_EXE` 指定带 libx264 的本机版本。

| 操作 | 直接执行 | 可以看到什么 |
| --- | --- | --- |
| 检查工程 | `python -m unittest -v` | 用临时生成的测试画稿走完所有主镜头，检查字幕起止、混合和片尾 |
| 生成空白字幕 | `python render.py template` | `out/template.srt`，16 条日文在上、中文在下的占位行 |
| 验证牵衣一帧 | `python render.py still --frame 150 --strength 0` | 只需准备 `assets/raw/tug.png` |
| 查看镜头编排 | `python render.py boards` | 输出 14 张以取样帧号命名的横屏 PNG |
| 输出无字幕视频 | `python render.py film` | `out/clean.mp4`，未传音轨时无声 |

最后两项需要按 [画稿布局](docs/画稿布局.md) 准备素材。这是从实际成片中整理出来的合成工程，画稿坐标与本片构图对应。**仓库不附带角色原画、第三方歌曲、歌词正文、参考视频或字体**。示例和测试可独立运行。完整导出需要自己准备有权使用的材料。

## 按原片节奏导出

1. 把对应的白底画稿存到 `assets/raw/`，去噪结果用同一文件名放在 `assets/strong/`。原片用 65% 强力稿与 35% 原稿混合一次。没有去噪结果时可加 `--strength 0`。
2. 运行 `npm run template`，把生成的文件复制为 `assets/cues.srt` 并填入文字。替换台词时保留每条两行。要移动时间点，请同步改 [subtitles.py](subtitles.py) 中的 `CUES` 并重新生成模板。
3. 准备与镜头对齐的约 29.6 秒 AAC 音轨和两份支持所需字形的字体。命令中的示例文件名可替换成实际路径。音轨按包复制，不自动裁切、变速或重新编码。

```sh
python render.py film --audio assets/voice.m4a --srt assets/cues.srt --ja-font assets/ja.ttc --zh-font assets/zh.ttf
```

结果为 `out/bilingual.mp4`，1920 × 1080、30 fps、H.264。去掉字幕和两个字体参数，可单独输出保留音频的无字幕版。想试不同混合比例时，使用 `--out` 指定不同输出目录。

## 从哪里改

- [composite.py](composite.py) 的 `art` 选择画面，`plate` 布置人物。改镜头边界时，同时更新 `CUTS` 和相关测试。第 356 至 498 帧的菜品与叉号由 `DISHES` 分开控制。
- [render.py](render.py) 的 `frames` 同时读取画面变化点和字幕边界。换字幕无需重画人物。增加连续变化时，把对应帧号加入 `CHANGES`，以免缓存提前定格。
- [demo.py](demo.py) 的 `trace` 按曲线累计长度截取笔画，`ease` 控制起落笔。把结束帧 876 改成 866，就能看到同一颗心提前三分之一秒闭合。

## 署名和来源

[Z1autumn](https://github.com/Z1autumn) 负责创意、选角、分镜修改与成片审定。OpenAI Codex 协助画稿生成与返工、编程、导出验证和文档整理。特蕾西娅、博士和阿米娅来自《明日方舟》，本作为非官方同人创作。

音频选段来自田村芽実[《無形有形》](https://www.jvcmusic.co.jp/-/Discography/A026138/VICL-65167.html)。原手书参考 [@ystty0《通常運転小娘と執事》](https://www.bilibili.com/video/BV1NS9iY9EuV/)，B 站版本由洛璃-鹅发布。也参考了[缪尔赛思版](https://www.bilibili.com/video/BV1yTKuzcE4v/)、[达妮娅版](https://www.bilibili.com/video/BV1t1Ed6REf3/)和[祀版](https://www.bilibili.com/video/BV19ECfzjEWR/)的画面编排。试穿裙参考 [ya / witchroy 的插画](https://www.pixiv.net/artworks/147477935)。

原创代码、制作笔记和纸兔演示按 [MIT](LICENSE) 发布。第三方作品与角色形象不包含在此许可内。
