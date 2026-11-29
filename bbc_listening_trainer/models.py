from __future__ import annotations

from dataclasses import dataclass, field


DIFFICULTY_TAGS = (
    "vocabulary",
    "linking",
    "reduction",
    "weak_form",
    "fast_speech",
    "accent",
    "long_sentence",
    "unfamiliar_collocation",
)


@dataclass
class Cue:
    """One subtitle cue or plain-text sentence unit."""

    text: str
    start: float | None = None  # seconds
    end: float | None = None


@dataclass
class ListeningBlock:
    index: int
    text: str
    start: float | None = None
    end: float | None = None
    chinese_gist: str = ""
    about: str = ""
    key_phrases: list[str] = field(default_factory=list)
    listening_tips: list[str] = field(default_factory=list)
    collocations: list[str] = field(default_factory=list)
    difficulty_tags: list[str] = field(default_factory=list)
    hard_words: list[str] = field(default_factory=list)  # for cloze blanks


@dataclass
class PracticeSet:
    hidden: str
    cloze: str
    keyword_hint: str
    answer: str


def format_ts(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    total = max(0, int(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
    return f"{m:02d}:{s:02d}.{ms:03d}"
