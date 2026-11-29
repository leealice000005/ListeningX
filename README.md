# ListeningX

本地英语精听台。视频和已有字幕并排播放，点一句就跳，单句循环、AB 复读、逐句笔记。

已有准确的 MP4 + SRT 时，不需要先等 Whisper 转写。没有字幕时，也可以从链接或本地音视频导入，再用本机 whisper.cpp 生成字幕。

## 适合

- 新闻、演讲、课文：你已经有视频（或音频）和文本
- 一句一句精听，并把难句收进「精听精练」
- 英文稿旁边放可选中文字幕、笔记和手写

## 不包含

- 跟读录音、发音打分、盲听和复述日程
- 安卓版和 iPhone 版

## 许可

版权归作者所有。任何人可以免费下载和使用，也可以免费分享。不可以出售，也不可以放进收费产品或付费课程。改过再发布的，必须写明基于 ListeningX，不能改一点就当成自己的原创。全文在 [LICENSE](LICENSE)。

## 下载

免费。在 [Releases](https://github.com/leealice000005/ListeningX/releases) 里下载 Source code (zip)。

- **Windows**：解压后双击 `Start ListeningX.bat`。电脑上需要 [Python 3.10+](https://www.python.org/downloads/)，安装时勾选 Add python.exe to PATH。
- **macOS**：解压后在终端运行 `./start.sh`。

浏览器打开 http://127.0.0.1:8765/ 。练习视频只保存在你自己的电脑里。

从链接导入或做朗读，还需要本机有 ffmpeg。只播放已经准备好的视频和字幕时，不需要。

Google Play、App Store、微软商店现在还不能直接上架。这个程序是在电脑上打开的本地精听台，商店要求单独的安卓或 iPhone 安装包，以及开发者账号。那些要本人注册和付费，不能从这里代交。

## 启动

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python3 -m ab_trainer
```

打开 http://127.0.0.1:8765/

macOS 也可以运行 `./start.sh`。

## 导入

1. **Import MP4 + SRT**：视频、英文字幕，中文字幕可选。这条路径不转写。
2. **Import Local Media** / **Import from URL**：没有字幕时，用本机 Whisper 生成。
3. **Import Reading**：PDF、Word、Pages、TXT，再用本地语音读出来。

练习库在 `ab_trainer/data/lessons/`，只留在你自己的电脑上，不包含在这个仓库里。
