from __future__ import annotations

import re

from .models import ListeningBlock, PracticeSet, format_ts

_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def build_practice(block: ListeningBlock) -> PracticeSet:
    text = block.text.strip()
    answer = text
    hidden = _hide_words(text)
    cloze = _cloze(text, block.hard_words or block.key_phrases)
    keyword = _keyword_hint(text, block.key_phrases or block.hard_words)
    return PracticeSet(hidden=hidden, cloze=cloze, keyword_hint=keyword, answer=answer)


def build_all_practice(blocks: list[ListeningBlock]) -> list[PracticeSet]:
    return [build_practice(b) for b in blocks]


def _hide_words(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        w = m.group(0)
        if len(w) <= 2:
            return w
        return "_" * max(3, min(len(w), 10))

    return _WORD_RE.sub(repl, text)


def _cloze(text: str, targets: list[str]) -> str:
    if not targets:
        # blank every 5th content word
        words = list(_WORD_RE.finditer(text))
        content = [m for m in words if len(m.group(0)) > 3]
        targets = [m.group(0) for m in content[2::5][:4]]

    result = text
    used = 0
    for t in targets:
        if used >= 5:
            break
        pattern = re.compile(rf"\b{re.escape(t)}\b", re.I)
        if pattern.search(result):
            result = pattern.sub(lambda m: "[" + "_" * max(4, len(m.group(0))) + "]", result, count=1)
            used += 1
    return result


def _keyword_hint(text: str, keys: list[str]) -> str:
    keys = [k for k in keys if k][:5]
    if not keys:
        words = _WORD_RE.findall(text)
        keys = [w for w in words if len(w) > 4][:3]
    hint_line = "提示词：" + " · ".join(keys) if keys else "提示词：（无）"
    skeleton = _WORD_RE.sub(lambda m: m.group(0) if len(m.group(0)) <= 3 else "…", text)
    return f"{hint_line}\n{skeleton}"


def practice_section_md(block: ListeningBlock, practice: PracticeSet) -> str:
    ts = ""
    if block.start is not None:
        ts = f" `{format_ts(block.start)} → {format_ts(block.end)}`"
    lines = [
        f"### Block {block.index}{ts}",
        "",
        "**A. 原文隐藏版**",
        "",
        practice.hidden,
        "",
        "**B. 听写填空版**",
        "",
        practice.cloze,
        "",
        "**C. 关键词提示版**",
        "",
        practice.keyword_hint,
        "",
        "**D. 完整答案版**",
        "",
        practice.answer,
        "",
    ]
    return "\n".join(lines)
