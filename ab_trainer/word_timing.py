"""Word-level timing for karaoke-style transcript highlight.

Source priority:
  1. whisper-cli --output-json-full token offsets (real)
  2. length-weighted estimate within a segment (estimated)
  3. none — sentence-level highlight only
"""

from __future__ import annotations

import json
import re
from pathlib import Path

WORDS_FILENAME = "words.json"
WHISPER_JSON_CANDIDATES = ("subtitle.json",)

_WORD_RE = re.compile(r"\S+")
_NORM_RE = re.compile(r"[^a-z0-9']+", re.I)


def _norm_token(s: str) -> str:
    t = (s or "").strip().lower()
    t = t.replace("\u2019", "'").replace("\u2018", "'")
    t = _NORM_RE.sub("", t)
    return t


def tokenize_display(text: str) -> list[str]:
    return _WORD_RE.findall(text or "")


def tokens_to_words(tokens: list[dict]) -> list[dict]:
    """Merge whisper subword tokens into space-delimited words with absolute times."""
    words: list[dict] = []
    cur: dict | None = None
    for t in tokens or []:
        if not isinstance(t, dict):
            continue
        text = t.get("text")
        if not isinstance(text, str) or not text:
            continue
        if text.startswith("[") and text.endswith("]"):
            continue
        off = t.get("offsets") if isinstance(t.get("offsets"), dict) else {}
        try:
            start = float(off.get("from", 0)) / 1000.0
            end = float(off.get("to", 0)) / 1000.0
        except (TypeError, ValueError):
            continue
        starts_word = text[:1].isspace() or cur is None
        piece = text.lstrip()
        if not piece and not starts_word:
            continue
        if starts_word:
            if cur and str(cur.get("word") or "").strip():
                words.append(cur)
            cur = {
                "word": piece,
                "start": round(start, 3),
                "end": round(end, 3),
            }
        else:
            assert cur is not None
            cur["word"] = str(cur.get("word") or "") + piece
            cur["end"] = round(end, 3)
    if cur and str(cur.get("word") or "").strip():
        words.append(cur)
    return words


def parse_whisper_full_json(path: Path) -> list[dict]:
    """Return flat word list from whisper --output-json-full file."""
    data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    segs = data.get("transcription")
    if not isinstance(segs, list):
        return []
    out: list[dict] = []
    for seg in segs:
        if not isinstance(seg, dict):
            continue
        toks = seg.get("tokens")
        if not isinstance(toks, list):
            continue
        out.extend(tokens_to_words(toks))
    return out


def find_whisper_json(out_dir: Path) -> Path | None:
    out_dir = Path(out_dir)
    for name in WHISPER_JSON_CANDIDATES:
        p = out_dir / name
        if p.is_file() and p.stat().st_size > 0:
            return p
    # newest *.json that looks like whisper output
    cands = sorted(
        (p for p in out_dir.glob("*.json") if p.name not in {"job.json", "meta.json"}),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for p in cands:
        try:
            data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and isinstance(data.get("transcription"), list):
            return p
    return None


def write_words_json(path: Path, words: list[dict], *, source: str = "whisper") -> Path:
    path = Path(path)
    payload = {
        "version": 1,
        "source": source,
        "word_count": len(words),
        "words": [
            {
                "word": str(w.get("word") or ""),
                "start": float(w["start"]),
                "end": float(w["end"]),
            }
            for w in words
            if w.get("word") is not None
            and w.get("start") is not None
            and w.get("end") is not None
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def build_words_json_from_whisper_dir(out_dir: Path) -> Path | None:
    """Parse whisper full JSON in out_dir and write words.json beside it."""
    src = find_whisper_json(out_dir)
    if not src:
        return None
    words = parse_whisper_full_json(src)
    if not words:
        return None
    return write_words_json(Path(out_dir) / WORDS_FILENAME, words, source="whisper")


def load_words_file(lesson_path: Path) -> dict | None:
    p = Path(lesson_path) / WORDS_FILENAME
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    words = data.get("words")
    if not isinstance(words, list):
        return None
    return data


def words_in_window(words: list[dict], start: float, end: float) -> list[dict]:
    """Pick words whose start lies in [start, end), with small edge tolerance."""
    if not words:
        return []
    lo = float(start) - 0.05
    hi = float(end) + 0.05
    picked: list[dict] = []
    for w in words:
        try:
            ws = float(w["start"])
            we = float(w["end"])
        except (KeyError, TypeError, ValueError):
            continue
        mid = (ws + we) / 2.0
        if (lo <= ws < hi) or (start <= mid < end):
            picked.append(
                {
                    "word": str(w.get("word") or ""),
                    "start": round(ws, 3),
                    "end": round(we, 3),
                }
            )
    return picked


def _try_consume_words(
    flat: list[dict], start_i: int, tokens: list[str]
) -> tuple[list[dict], int] | None:
    """Consume flat words starting at start_i to cover tokens. None if mismatch."""
    wi = start_i
    n = len(flat)
    matched: list[dict] = []
    for tok in tokens:
        # Skip orphan punctuation-only whisper tokens
        while wi < n and not _norm_token(str(flat[wi].get("word") or "")):
            fw = str(flat[wi].get("word") or "")
            # If display token is also punct-only, allow match below
            if not _norm_token(tok):
                break
            if fw.strip() and not _norm_token(fw):
                wi += 1
                continue
            break
        if wi >= n:
            return None
        fw = str(flat[wi].get("word") or "")
        if _norm_token(tok) != _norm_token(fw):
            return None
        try:
            ws = float(flat[wi]["start"])
            we = float(flat[wi]["end"])
        except (KeyError, TypeError, ValueError):
            return None
        matched.append({"word": tok, "start": round(ws, 3), "end": round(we, 3)})
        wi += 1
    return matched, wi


def _resync_index(flat: list[dict], from_i: int, first_token: str, *, limit: int = 40) -> int | None:
    """Find upcoming flat word matching first_token (recover after a bad segment)."""
    want = _norm_token(first_token)
    if not want:
        return from_i
    end = min(len(flat), from_i + limit)
    for i in range(from_i, end):
        if _norm_token(str(flat[i].get("word") or "")) == want:
            return i
    return None


def estimate_word_timing(tokens: list[str], start: float, end: float) -> list[dict]:
    """Length-weighted estimated timing. Mark source separately at attach time."""
    if not tokens:
        return []
    start = float(start)
    end = float(end)
    if end <= start:
        end = start + max(0.4, 0.12 * len(tokens))
    duration = end - start

    weights: list[float] = []
    for i, tok in enumerate(tokens):
        core = _norm_token(tok) or tok
        w = max(1.0, float(len(core)))
        if i > 0:
            prev = tokens[i - 1]
            if prev.endswith((",", ";", ":")):
                w += 1.2
            elif prev.endswith((".", "!", "?")):
                w += 0.4
        weights.append(w)
    total = sum(weights) or 1.0
    out: list[dict] = []
    t = start
    for i, tok in enumerate(tokens):
        slice_dur = duration * (weights[i] / total)
        if i == len(tokens) - 1:
            we = end
        else:
            we = t + slice_dur
        out.append(
            {
                "word": tok,
                "start": round(t, 3),
                "end": round(we, 3),
            }
        )
        t = we
    return out


def attach_words_to_segments(
    segments: list[dict],
    words_payload: dict | None,
) -> list[dict]:
    """Attach per-segment `words` + `word_timing_source` for the API.

    - whisper + sequential text match → real timings (surface forms from display)
    - whisper + mismatch → no words (sentence-level only)
    - no words file → estimated from display text
    """
    flat: list[dict] = []
    file_source = "whisper"
    if isinstance(words_payload, dict):
        raw = words_payload.get("words")
        if isinstance(raw, list):
            flat = [w for w in raw if isinstance(w, dict)]
        file_source = str(words_payload.get("source") or "whisper")

    out: list[dict] = []
    wi = 0
    for seg in segments:
        start = float(seg.get("start") or 0)
        end = float(seg.get("end") or start)
        display = str(seg.get("text") or "")
        tokens = tokenize_display(display)
        row = dict(seg)

        if flat:
            matched = None
            consumed_to = wi
            if tokens:
                trial = _try_consume_words(flat, wi, tokens)
                if trial is None and tokens:
                    sync = _resync_index(flat, wi, tokens[0])
                    if sync is not None:
                        trial = _try_consume_words(flat, sync, tokens)
                if trial is not None:
                    matched, consumed_to = trial
            else:
                matched, consumed_to = [], wi

            if matched is not None and len(matched) == len(tokens):
                row["words"] = matched
                row["word_timing_source"] = file_source
                wi = consumed_to
            else:
                # Structural edit / drift — do not guess wrong karaoke for this cue
                row["words"] = []
                row["word_timing_source"] = "unavailable"
                # Keep wi; next segment may resync
        else:
            estimated = estimate_word_timing(tokens, start, end)
            row["words"] = estimated
            row["word_timing_source"] = "estimated" if estimated else "none"

        out.append(row)
    return out


def copy_words_into_lesson(lesson_dest: Path, words_src: Path | None) -> bool:
    if not words_src or not Path(words_src).is_file():
        return False
    dest = Path(lesson_dest) / WORDS_FILENAME
    dest.write_bytes(Path(words_src).read_bytes())
    return True
