# ListeningX

本地英语精听台。视频和已有字幕并排播放，点一句就跳，单句循环、AB 复读、逐句笔记。

已有准确的 MP4 + SRT 时，不需要先等 Whisper 转写。没有字幕时，也可以从链接或本地音视频导入，再用本机 whisper.cpp 生成字幕。

## 适合

- 新闻、演讲、课文：你已经有视频（或音频）和文本
- 一句一句精听，并把难句收进「精听精练」
- 英文稿旁边放可选中文字幕、笔记和手写

## 不包含

- 跟读录音、发音打分、盲听和复述日程
- 手机版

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
