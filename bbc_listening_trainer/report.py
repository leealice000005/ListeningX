from __future__ import annotations

from pathlib import Path

from .models import ListeningBlock, PracticeSet, format_ts
from .practice import practice_section_md


def write_listening_report(
    blocks: list[ListeningBlock],
    practices: list[PracticeSet],
    out_path: str | Path,
    *,
    source: str = "",
    mode: str = "rules",
) -> Path:
    out_path = Path(out_path)
    lines: list[str] = [
        "# BBC Listening Report",
        "",
        f"- Source: `{source}`" if source else "- Source: (stdin/unknown)",
        f"- Mode: `{mode}`",
        f"- Blocks: **{len(blocks)}**",
        "",
        "## How to use",
        "",
        "1. 先不看原文，只听对应时间段。",
        "2. 用练习 A → B → C，最后才看 D。",
        "3. 每个 Block 只盯「影响听懂」的词，不要背简单词。",
        "",
        "---",
        "",
    ]

    for block, practice in zip(blocks, practices):
        lines.append(_block_analysis_md(block))
        lines.append(practice_section_md(block, practice))
        lines.append("---")
        lines.append("")

    out_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return out_path


def _block_analysis_md(block: ListeningBlock) -> str:
    ts = "—"
    if block.start is not None:
        ts = f"{format_ts(block.start)} → {format_ts(block.end)}"
    tags = ", ".join(f"`{t}`" for t in block.difficulty_tags) or "（未标出明显难点）"
    keys = ", ".join(f"**{k}**" for k in block.key_phrases) or "—"
    cols = ", ".join(f"`{c}`" for c in block.collocations) or "—"
    tips = "\n".join(f"- {t}" for t in block.listening_tips) or "- （无明显规则提示）"

    return "\n".join(
        [
            f"## Block {block.index}",
            "",
            f"**时间：** {ts}",
            "",
            "### 原文",
            "",
            block.text,
            "",
            "### 中文大意",
            "",
            block.chinese_gist,
            "",
            "### 这一段在讲什么",
            "",
            block.about,
            "",
            "### 影响听懂的词/词组（≤5）",
            "",
            keys,
            "",
            "### 听力难点（连读 / 弱读 / 吞音 / 重音等）",
            "",
            tips,
            "",
            "### 常见固定搭配",
            "",
            cols,
            "",
            "### 听力难度来源",
            "",
            tags,
            "",
            "### 精听练习",
            "",
        ]
    )
