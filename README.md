# 麻烦女友 · 特蕾西娅手书

[![白底无字封面。左边递包，中间鼓脸，右边选裙](assets/cover.jpg)](assets/cover.jpg)

**[生图提示词](prompts/README.md) · [视频封面 JPG](assets/cover.jpg) · [封面原画 PNG](assets/raw/jacket.png) · [封面提示词](prompts/jacket.txt)**

**黑白简笔版**　她先在左边拎起一条裙子。过了 32 帧，左边的身影淡下去，右边的她就穿着这条裙子出现了。这两个动作来自同一张画。整支《明日方舟》同人手书的线条和黑白配色也从这张画定下来。

**29.6 秒 · 9 张底稿 · 14 个主画面 · 16 条双语字幕 · 888 帧**

- [原画](assets/raw/)和[去噪稿](assets/strong/)各 10 张，包含九张正片底稿和一张封面。可以先看[选裙与试穿的双幅稿](assets/raw/dress.png)。
- [11 份生图提示词](prompts/README.md)按画稿索引，注明参考图的顺序和用途。选裙图保留了[最初的构图要求](prompts/dress-base.txt)和[最后的表情修改](prompts/dress.txt)。
- [制作笔记](docs/制作笔记.md) 记录了怎样减少碎发线、让试穿晚一拍出现，以及怎样把双拳留在字幕上方。
- [画稿布局](docs/画稿布局.md) 列出每张画的尺寸和切分位置，另有一张独立的白底无字封面。
- 仍在使用旧版 13 张底稿的项目，可查看[对应的代码与文档](https://github.com/Z1autumn/theresa-animatic/tree/791d748362aec00660829c99e722af30f121a086)。

## 用仓库里的画稿导出正片

可以[直接下载本项目](https://github.com/Z1autumn/theresa-animatic/archive/refs/heads/main.zip)，也可以用 Git 克隆仓库。

```sh
git clone https://github.com/Z1autumn/theresa-animatic.git
cd theresa-animatic
```

准备 Python 3.10 或以上版本。建议在虚拟环境内运行。在解压或克隆得到的项目根目录执行以下命令。

```sh
python -m pip install -r requirements.txt
python render.py film
python render.py cover
```

打开 `out/clean.mp4` 看 29.6 秒无声正片。默认把 [1600 × 900 的投稿 JPG](assets/cover.jpg) 嵌入 MP4 的封面字段，保留第一帧递包的画面。`python render.py cover` 可从原画另行生成 `out/cover.jpg`。随仓库提供的两套画稿已经配好，无需下载去噪模型或调用生图服务。FFmpeg 默认由 imageio-ffmpeg 提供，也可用 `FFMPEG_EXE` 指定带 libx264 的本机版本。

需要换图时运行 `python render.py film --cover out/cover.jpg`。加 `--no-cover` 可关闭嵌入。播放器若只显示首帧，仍可在投稿时单独选择 JPG。

| 操作 | 直接执行 | 可以看到什么 |
| --- | --- | --- |
| 检查工程 | `python -m unittest -v` | 用临时生成的测试画稿走完所有主镜头，检查字幕起止、混合和片尾 |
| 生成空白字幕 | `python render.py template` | `out/template.srt`，16 条日文在上、中文在下的占位行 |
| 查看选裙和试穿 | `python render.py still --frame 220` 和 `python render.py still --frame 265` | 先看举着衣架的表情，再看全身试穿图 |
| 导出无字封面 | `python render.py cover` 或 `npm run cover` | 用单独的 `jacket.png` 生成 1600 × 900 的 `out/cover.jpg` |
| 查看镜头编排 | `python render.py boards` | 输出 14 张以取样帧号命名的横屏 PNG |
| 输出无字幕视频 | `python render.py film` | `out/clean.mp4`，未传音轨时无声 |

默认按 **65% 去噪稿 + 35% 原稿** 混合。在命令后加 `--strength 0` 可单独看原稿的效果。用自己的画替换时，可在单独目录下建立 `raw/` 和 `strong/`，用 `--assets` 指向该目录，保留仓库里的定稿。

## 加入配音与双语字幕

仓库未附歌曲、歌词正文、参考视频或字体。请自行准备有权使用的音轨、文字和字体。

1. 运行 `python render.py template`，把生成的文件复制为 `assets/cues.srt` 并填入文字。替换台词时保留每条两行。要移动时间点，请同步改 [subtitles.py](subtitles.py) 中的 `CUES` 并重新生成模板。
2. 准备与镜头对齐的约 29.6 秒 AAC 音轨和两份支持所需字形的字体。命令中的示例文件名可替换成实际路径。音轨按包复制，不自动裁切、变速或重新编码。

```sh
python render.py film --audio assets/voice.m4a --audio-language jpn --srt assets/cues.srt --ja-font assets/ja.ttc --zh-font assets/zh.ttf
```

结果为 `out/bilingual.mp4`，1920 × 1080、30 fps、H.264。`--audio-language jpn` 将日语音轨标记为日语，使用其他语言时请修改或省略该选项。字幕直接叠在画面上，白色描边把字和黑裙隔开。去掉字幕和两个字体参数，可单独输出保留音频的无字幕版。想试不同混合比例时，使用 `--out` 指定不同输出目录。

## 单看红线画心的节奏

![纸兔给你寄一颗心](docs/heart.gif)

运行 `npm run demo` 或 `python demo.py`，打开 `out/demo.mp4` 或 `out/heart.gif`。纸兔是独立的 4 秒无声示例，沿用了正片第 851 至 876 帧的画心节奏。

## 从哪里改

- [composite.py](composite.py) 中的 `SPLITS` 控制六张双幅稿的切分位置，`plate` 布置人物，`art` 按 `CUTS` 选择画面。第 356 至 498 帧的人物一直没换，菜品和叉号由 `DISHES` 分开控制。
- 选裙、看菜单、抱臂三张画在下一幅出现时分别保留 42%、22%、49% 的墨色。这三个值可在 `plate` 里调用 `lighten` 的地方单独调整。片尾的 `finish` 会随小指上的红线位置调整接线点。
- [render.py](render.py) 的 `frames` 同时读取画面变化点和字幕边界。换字幕无需重画人物。增加连续变化时，把对应帧号加入 `CHANGES`，以免缓存提前定格。
- [demo.py](demo.py) 的 `trace` 按曲线累计长度截取笔画，`ease` 控制起落笔。把结束帧 876 改成 866，就能看到同一颗心提前三分之一秒闭合。

## 署名和来源

[Z1autumn](https://github.com/Z1autumn) 负责创意、选角、分镜修改与成片审定。OpenAI Codex 协助画稿生成与返工、编程、导出验证和文档整理。特蕾西娅、博士和阿米娅来自《明日方舟》，本作为非官方同人创作。

音频选段来自田村芽実[《無形有形》](https://www.jvcmusic.co.jp/-/Discography/A026138/VICL-65167.html)。原手书参考 [@ystty0《通常運転小娘と執事》](https://www.bilibili.com/video/BV1NS9iY9EuV/)，B 站版本由洛璃-鹅发布。也参考了[缪尔赛思版](https://www.bilibili.com/video/BV1yTKuzcE4v/)、[达妮娅版](https://www.bilibili.com/video/BV1t1Ed6REf3/)和[祀版](https://www.bilibili.com/video/BV19ECfzjEWR/)的画面编排。试穿裙参考 [ya / witchroy 的插画](https://www.pixiv.net/artworks/147477935)。

原创代码、制作笔记和纸兔演示按 [MIT](LICENSE) 发布。仓库中的同人原画、去噪稿和封面供查看制作过程与复现分镜使用。上述 MIT 许可不涵盖这些图片、角色形象或其他第三方作品。
