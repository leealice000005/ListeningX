from __future__ import annotations

import re

from .models import Cue, ListeningBlock

_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text))


def segment_cues(
    cues: list[Cue],
    *,
    max_sentences: int = 4,
    max_words: int = 55,
    gap_seconds: float = 1.8,
) -> list[ListeningBlock]:
    """Group cues into meaning blocks / thought groups (~1–4 sentences)."""
    if not cues:
        return []

    # First merge short caption lines into sentence-ish units when timestamps exist
    units = _merge_caption_fragments(cues)

    blocks: list[ListeningBlock] = []
    bucket: list[Cue] = []
    sent_count = 0

    def flush() -> None:
        nonlocal bucket, sent_count
        if not bucket:
            return
        text = " ".join(c.text.strip() for c in bucket).strip()
        text = re.sub(r"\s+", " ", text)
        starts = [c.start for c in bucket if c.start is not None]
        ends = [c.end for c in bucket if c.end is not None]
        blocks.append(
            ListeningBlock(
                index=len(blocks) + 1,
                text=text,
                start=min(starts) if starts else None,
                end=max(ends) if ends else None,
            )
        )
        bucket = []
        sent_count = 0

    for cue in units:
        if not bucket:
            bucket = [cue]
            sent_count = _sentence_hits(cue.text)
            continue

        prev = bucket[-1]
        gap = None
        if cue.start is not None and prev.end is not None:
            gap = cue.start - prev.end

        next_text = " ".join(c.text for c in bucket + [cue])
        next_words = word_count(next_text)
        next_sents = sent_count + _sentence_hits(cue.text)

        should_break = False
        if gap is not None and gap >= gap_seconds:
            should_break = True
        elif next_sents > max_sentences:
            should_break = True
        elif next_words > max_words and sent_count >= 1:
            should_break = True
        elif _looks_new_thought(prev.text, cue.text) and sent_count >= 1 and word_count(
            " ".join(c.text for c in bucket)
        ) >= 12:
            should_break = True

        if should_break:
            flush()
            bucket = [cue]
            sent_count = _sentence_hits(cue.text)
        else:
            bucket.append(cue)
            sent_count = next_sents

    flush()
    return blocks


def _sentence_hits(text: str) -> int:
    ends = len(re.findall(r"[.!?]+(?:\s|$)", text))
    return max(1, ends) if text.strip() else 0


def _looks_new_thought(prev: str, curr: str) -> bool:
    """Heuristic discourse shifts useful for field reports / news."""
    starters = (
        "but ",
        "however",
        "meanwhile",
        "elsewhere",
        "separately",
        "earlier",
        "later",
        "now ",
        "and then",
        "police",
        "officials",
        "witnesses",
        "according to",
        "bbc",
        "i asked",
        "we asked",
        "here ",
        "across ",
        "further ",
    )
    low = curr.lower().lstrip("\"'")
    if any(low.startswith(s) for s in starters):
        return True
    if prev.rstrip().endswith((".", "!", "?")) and low[:1].isupper():
        # new sentence after a full stop — soft signal only if previous was long
        return word_count(prev) >= 22
    return False


def _merge_caption_fragments(cues: list[Cue]) -> list[Cue]:
    """Join consecutive short subtitle lines that clearly continue one sentence."""
    if not cues or all(c.start is None for c in cues):
        # plain text already sentence-split
        return cues

    out: list[Cue] = []
    buf: Cue | None = None

    for cue in cues:
        if buf is None:
            buf = Cue(text=cue.text, start=cue.start, end=cue.end)
            continue

        gap = 0.0
        if cue.start is not None and buf.end is not None:
            gap = cue.start - buf.end

        cont = (
            gap < 0.55
            and not buf.text.rstrip().endswith((".", "!", "?", "…"))
            and word_count(buf.text) < 28
        )
        if cont:
            buf = Cue(
                text=(buf.text.rstrip() + " " + cue.text.lstrip()).strip(),
                start=buf.start,
                end=cue.end if cue.end is not None else buf.end,
            )
        else:
            out.append(buf)
            buf = Cue(text=cue.text, start=cue.start, end=cue.end)

    if buf is not None:
        out.append(buf)
    return out
