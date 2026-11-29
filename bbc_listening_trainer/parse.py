from __future__ import annotations

import re
from pathlib import Path

from .models import Cue

_TIME_RE = re.compile(
    r"(?P<h>\d{1,2}):(?P<m>\d{2}):(?P<s>\d{2})[.,](?P<ms>\d{1,3})"
    r"|(?P<m2>\d{1,2}):(?P<s2>\d{2})[.,](?P<ms2>\d{1,3})"
)
_VTT_TS = re.compile(
    r"(?P<a>\d{1,2}:\d{2}:\d{2}[.,]\d{1,3}|\d{1,2}:\d{2}[.,]\d{1,3})"
    r"\s*-->\s*"
    r"(?P<b>\d{1,2}:\d{2}:\d{2}[.,]\d{1,3}|\d{1,2}:\d{2}[.,]\d{1,3})"
)
_TAG_RE = re.compile(r"<[^>]+>")
_SPEAKER_RE = re.compile(r"^\[?[A-Z][A-Za-z .'-]{0,40}\]?:\s+")


def parse_timestamp(value: str) -> float:
    value = value.strip().replace(",", ".")
    m = _TIME_RE.fullmatch(value)
    if not m:
        raise ValueError(f"Bad timestamp: {value!r}")
    if m.group("h") is not None:
        h = int(m.group("h"))
        mi = int(m.group("m"))
        s = int(m.group("s"))
        ms = int(m.group("ms").ljust(3, "0")[:3])
    else:
        h = 0
        mi = int(m.group("m2"))
        s = int(m.group("s2"))
        ms = int(m.group("ms2").ljust(3, "0")[:3])
    return h * 3600 + mi * 60 + s + ms / 1000


def clean_caption_text(text: str) -> str:
    text = _TAG_RE.sub("", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    text = text.replace("&lt;", "<").replace("&gt;", ">")
    text = re.sub(r"\s+", " ", text).strip()
    text = _SPEAKER_RE.sub("", text)
    return text


def _split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[\"'A-Z])", text)
    return [p.strip() for p in parts if p.strip()]


def parse_txt(path: Path) -> list[Cue]:
    raw = path.read_text(encoding="utf-8").strip()
    cues: list[Cue] = []
    for para in re.split(r"\n\s*\n", raw):
        para = re.sub(r"\s+", " ", para).strip()
        if not para:
            continue
        for sent in _split_sentences(para):
            cues.append(Cue(text=sent))
    if not cues and raw:
        for sent in _split_sentences(raw.replace("\n", " ")):
            cues.append(Cue(text=sent))
    return cues


def parse_srt(path: Path) -> list[Cue]:
    raw = path.read_text(encoding="utf-8-sig")
    blocks = re.split(r"\n\s*\n", raw.strip())
    cues: list[Cue] = []
    for block in blocks:
        lines = [ln.strip("\ufeff") for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        # optional index line
        i = 0
        if lines[0].isdigit():
            i = 1
        if i >= len(lines):
            continue
        ts = lines[i]
        m = _VTT_TS.search(ts)
        if not m:
            continue
        start = parse_timestamp(m.group("a"))
        end = parse_timestamp(m.group("b"))
        text = clean_caption_text(" ".join(lines[i + 1 :]))
        if text:
            cues.append(Cue(text=text, start=start, end=end))
    return cues


def parse_vtt(path: Path) -> list[Cue]:
    raw = path.read_text(encoding="utf-8-sig")
    lines = raw.splitlines()
    cues: list[Cue] = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.upper().startswith("WEBVTT") or line.startswith("NOTE"):
            i += 1
            continue
        m = _VTT_TS.search(line)
        if not m:
            # optional cue id on previous line — already skipped by advancing
            i += 1
            continue
        start = parse_timestamp(m.group("a"))
        end = parse_timestamp(m.group("b"))
        i += 1
        text_lines: list[str] = []
        while i < len(lines) and lines[i].strip():
            text_lines.append(lines[i])
            i += 1
        text = clean_caption_text(" ".join(text_lines))
        if text:
            cues.append(Cue(text=text, start=start, end=end))
        i += 1
    return cues


def load_transcript(path: str | Path) -> list[Cue]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix == ".srt":
        return parse_srt(path)
    if suffix == ".vtt":
        return parse_vtt(path)
    if suffix in {".txt", ".md"}:
        return parse_txt(path)
    # sniff
    head = path.read_text(encoding="utf-8-sig")[:200].upper()
    if "WEBVTT" in head:
        return parse_vtt(path)
    if "-->" in head or re.search(r"^\d+\s*$", path.read_text(encoding="utf-8-sig")[:40], re.M):
        return parse_srt(path)
    return parse_txt(path)
