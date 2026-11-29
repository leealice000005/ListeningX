from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .models import ListeningBlock

_DATA = Path(__file__).parent / "data"
_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_VOWELS = set("aeiouAEIOU")


@lru_cache(maxsize=1)
def _common_words() -> set[str]:
    path = _DATA / "common_words.txt"
    words: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        w = line.strip().lower()
        if w and not w.startswith("#"):
            words.add(w)
    return words


@lru_cache(maxsize=1)
def _weak_forms() -> dict[str, str]:
    return json.loads((_DATA / "weak_forms.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _reductions() -> dict:
    return json.loads((_DATA / "reductions.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _collocations() -> list[str]:
    items = json.loads((_DATA / "collocations.json").read_text(encoding="utf-8"))
    return sorted(items, key=len, reverse=True)


def tokenize(text: str) -> list[str]:
    return _WORD_RE.findall(text)


def analyze_block(block: ListeningBlock) -> ListeningBlock:
    """Fill rule-based listening fields. Does not require an LLM."""
    text = block.text
    lower = text.lower()
    words = tokenize(text)
    tags: set[str] = set()
    tips: list[str] = []
    key_phrases: list[str] = []
    collocations: list[str] = []

    # --- collocations first (longer phrases win; skip substrings of already kept ones) ---
    matched_cols = [col for col in _collocations() if col in lower]
    for col in matched_cols:
        if any(col in kept for kept in collocations):
            continue
        collocations.append(col)
        tags.add("unfamiliar_collocation")
        _add_key(key_phrases, col)
        if len(collocations) >= 4:
            break

    # --- vocabulary: only less-common leftovers not covered by collocations ---
    hard: list[str] = []
    for w in words:
        lw = w.lower()
        if lw in _common_words() or len(lw) <= 3:
            continue
        if any(lw in c.split() for c in matched_cols):
            continue
        if lw not in hard:
            hard.append(lw)
    # Prefer longer / more specific forms
    hard.sort(key=lambda w: (-len(w), w))
    hard = hard[:5]
    for h in hard:
        _add_key(key_phrases, h)
    if hard:
        tags.add("vocabulary")

    # --- long sentence ---
    if len(words) >= 28 or (len(words) >= 22 and text.count(",") >= 2):
        tags.add("long_sentence")
        tips.append(
            f"长句（约 {len(words)} 词）：先抓主语 + 主要动词，再听从句/插入语。"
        )

    # --- weak forms ---
    wf = _weak_forms()
    weak_hits = []
    for w in words:
        lw = w.lower()
        if lw in wf:
            weak_hits.append(f"{lw} → {wf[lw]}")
    weak_uniq = _dedupe(weak_hits)
    if len(weak_uniq) >= 2:
        tags.add("weak_form")
        tips.append("弱读：" + "；".join(weak_uniq[:4]))

    # --- reductions / contractions ---
    red = _reductions()
    for full, spoken in red["reductions"]:
        if full in lower:
            tags.add("reduction")
            tips.append(f"缩约/弱化：{full} 常听成 {spoken}")
            _add_key(key_phrases, full)
    for c in red["contractions_listen"]:
        if c in lower:
            tags.add("reduction")
            tips.append(f"注意缩略：…{c}（快速一带而过）")
            break

    # --- linking (consonant → vowel across word boundary) ---
    linking = []
    for a, b in zip(words, words[1:]):
        if a[-1].isalpha() and b[0].isalpha():
            if a[-1] not in _VOWELS and b[0] in _VOWELS:
                linking.append(f"{a} {b}")
    if linking:
        tags.add("linking")
        show = linking[:3]
        tips.append("连读：" + "；".join(f"{p} → {p.replace(' ', '‿')}" for p in show))

    # --- fast speech from timestamps ---
    if block.start is not None and block.end is not None:
        dur = max(0.01, block.end - block.start)
        wps = len(words) / dur
        if wps >= 3.2 and len(words) >= 8:
            tags.add("fast_speech")
            tips.append(f"语速偏快（约 {wps:.1f} 词/秒）：适合 A-B 循环精听。")

    # accent: cannot detect from text alone — leave unset in rule mode

    about = _guess_about(text)
    chinese = "（规则模式：未生成中文大意。可用 --llm 补充，或自行填写。）"

    tips = _dedupe(tips)[:6]
    key_phrases = key_phrases[:5]
    blank_targets = [k for k in key_phrases if " " not in k][:4] or key_phrases[:3]

    block.chinese_gist = chinese
    block.about = about
    block.key_phrases = key_phrases
    block.listening_tips = tips
    block.collocations = collocations
    block.difficulty_tags = sorted(tags)
    block.hard_words = blank_targets
    return block


def _add_key(keys: list[str], item: str) -> None:
    if item and item not in keys and len(keys) < 5:
        keys.append(item)


def analyze_blocks(blocks: list[ListeningBlock]) -> list[ListeningBlock]:
    return [analyze_block(b) for b in blocks]


def _guess_about(text: str) -> str:
    low = text.lower()
    rules = [
        (("police", "officers", "arrest", "crime", "suspect"), "警方/执法相关陈述"),
        (("witness", "saw", "heard", "told us", "local people"), "目击者或当地人说法"),
        (("minister", "government", "official", "parliament"), "官方/政府表态"),
        (("hospital", "injured", "killed", "died", "casualties"), "伤亡/医疗信息"),
        (("here", "behind me", "scene", "street", "outside"), "现场定场/环境描写"),
        (("earlier", "overnight", "this morning", "last night"), "时间背景"),
        (("bbc", "our correspondent", "i'm", "reporting"), "记者出镜/报道引导"),
    ]
    for keys, label in rules:
        if any(k in low for k in keys):
            return label
    # fallback: first ~12 words as topic hint
    words = tokenize(text)
    head = " ".join(words[:12])
    return f"叙述进展：{head}…" if words else "内容片段"


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out
