from __future__ import annotations

from pathlib import Path

from .models import ListeningBlock, format_ts


def write_listening_plan(
    blocks: list[ListeningBlock],
    out_path: str | Path,
    *,
    source: str = "",
) -> Path:
    out_path = Path(out_path)
    hard = _rank_hard(blocks)
    ab_loop = [b for b in blocks if "fast_speech" in b.difficulty_tags or "linking" in b.difficulty_tags]
    if not ab_loop:
        ab_loop = hard[:3]
    shadow = [
        b
        for b in blocks
        if "long_sentence" not in b.difficulty_tags
        and len(b.text.split()) <= 28
        and ("linking" in b.difficulty_tags or "weak_form" in b.difficulty_tags or "reduction" in b.difficulty_tags)
    ]
    if not shadow:
        shadow = [b for b in blocks if len(b.text.split()) <= 24][:4]

    lines = [
        "# BBC Listening Plan",
        "",
        f"- Source: `{source}`" if source else "- Source: (unknown)",
        f"- Total blocks: **{len(blocks)}**",
        "",
        "## 第一遍：建立大意（不要抠词）",
        "",
        "目标：听懂「谁 / 在哪 / 发生了什么」。",
        "",
        "做法：",
        "1. 按时间轴连续听完整段（或整条报道）。",
        "2. 只在纸上写 3–5 个关键词，不要查词典。",
        "3. 对照下面「各段在讲什么」自检大意是否沾边。",
        "",
        "### 各段在讲什么（速览）",
        "",
    ]

    for b in blocks:
        ts = format_ts(b.start) if b.start is not None else "—"
        lines.append(f"- **Block {b.index}** ({ts}): {b.about}")

    lines += [
        "",
        "## 第二遍：盯听力障碍点",
        "",
        "目标：找出「为什么没听懂」——是生词、连读、弱读，还是太快。",
        "",
        "优先精听这些 Block（难度较高）：",
        "",
    ]

    for b in hard[:5]:
        tags = ", ".join(b.difficulty_tags) or "general"
        ts = _span(b)
        lines.append(f"- **Block {b.index}** {ts} — `{tags}`")
        if b.key_phrases:
            lines.append(f"  - 先盯：{', '.join(b.key_phrases)}")
        for tip in b.listening_tips[:2]:
            lines.append(f"  - {tip}")

    lines += [
        "",
        "第二遍时对每个优先段：",
        "1. 先听 → 口说复述大意",
        "2. 再看 `listening_report.md` 里该 Block 的难点提示",
        "3. 用练习 **B 听写填空** 检查关键信息是否听出",
        "",
        "## 适合 A-B Loop 的位置",
        "",
        "把播放器循环设在这些时间段（或对应 Block），每次只循环 5–8 遍：",
        "",
    ]

    if ab_loop:
        for b in ab_loop[:6]:
            lines.append(f"- **Block {b.index}** {_span(b)}")
            reason = []
            if "fast_speech" in b.difficulty_tags:
                reason.append("语速快")
            if "linking" in b.difficulty_tags:
                reason.append("连读多")
            if "reduction" in b.difficulty_tags:
                reason.append("缩约/吞音")
            if reason:
                lines.append(f"  - 原因：{' + '.join(reason)}")
            lines.append(f"  - 片段：{b.text[:120]}{'…' if len(b.text) > 120 else ''}")
    else:
        lines.append("- （未检测到明显快语速/连读段；可任选难词最多的 2–3 个 Block。）")

    lines += [
        "",
        "## 适合 Shadowing 的句子",
        "",
        "选不太长、有弱读/连读的句子：听一句，跟读一句，嘴型跟上节奏。",
        "",
    ]

    if shadow:
        for b in shadow[:6]:
            lines.append(f"- **Block {b.index}** {_span(b)}")
            lines.append(f"  - {b.text}")
            if b.listening_tips:
                lines.append(f"  - 注意：{b.listening_tips[0]}")
    else:
        lines.append("- 可从较短的 Block 开始，整段跟读。")

    lines += [
        "",
        "## 建议练习顺序（25–40 分钟）",
        "",
        "1. **5 min** 第一遍通听 + 写大意关键词",
        "2. **10–15 min** 第二遍：优先 Block 精听 + 填空 B",
        "3. **8 min** A-B loop 2 个最难点",
        "4. **5–8 min** Shadowing 2–3 句",
        "5. **最后** 才看完整答案 D，核对漏听",
        "",
        "## 提醒",
        "",
        "- 不要把时间花在已经认识、也不影响理解的简单词上。",
        "- 同一条 BBC 报道宁可精听 3 个 Block，也不要泛听 20 个却不复查。",
        "- 明天用同一份 `listening_report.md` 只做 A/B，不看 D，测保留率。",
        "",
    ]

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _span(b: ListeningBlock) -> str:
    if b.start is None:
        return ""
    return f"`{format_ts(b.start)} → {format_ts(b.end)}`"


def _rank_hard(blocks: list[ListeningBlock]) -> list[ListeningBlock]:
    weight = {
        "fast_speech": 3,
        "linking": 2,
        "reduction": 2,
        "weak_form": 1,
        "vocabulary": 2,
        "long_sentence": 2,
        "unfamiliar_collocation": 2,
        "accent": 1,
    }

    def score(b: ListeningBlock) -> tuple[int, int]:
        s = sum(weight.get(t, 1) for t in b.difficulty_tags)
        return (s, len(b.key_phrases))

    return sorted(blocks, key=score, reverse=True)
