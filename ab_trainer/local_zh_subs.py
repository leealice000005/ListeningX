"""Local bilingual subtitles: dual SRT match + in-block EN/ZH split.

No cloud translation. Chinese is stored in translations_zh.json by segment_id.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from .lessons import (
    _SRT_TAG_RE,
    _SRT_TS_LINE,
    _parse_srt_ts,
    _read_text_utf8,
    lesson_dir,
    load_lesson,
    parse_srt_segments,
    segments_to_srt,
    write_transcript_exports,
)
from .translations_zh import save_translations_zh

_ZH_LANG_TAGS = {
    "zh",
    "chi",
    "zho",
    "cmn",
    "zh-cn",
    "zh-hans",
    "zh-hant",
    "zh-tw",
    "chinese",
}
_EN_LANG_TAGS = {"en", "eng", "english"}

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def _cjk_count(s: str) -> int:
    return len(_CJK_RE.findall(s or ""))


def _latin_count(s: str) -> int:
    return len(_LATIN_RE.findall(s or ""))


def line_is_cjk_dominant(s: str) -> bool:
    cjk = _cjk_count(s)
    latin = _latin_count(s)
    if cjk <= 0:
        return False
    return cjk >= max(1, latin)


def line_is_latin_dominant(s: str) -> bool:
    cjk = _cjk_count(s)
    latin = _latin_count(s)
    if latin <= 0:
        return False
    return latin > cjk


def split_bilingual_lines(lines: list[str]) -> tuple[str, str | None]:
    """Split cue text lines into (english, chinese|None).

    Typical:
      How are you doing?
      你最近怎么样？
    """
    cleaned = []
    for ln in lines:
        t = _SRT_TAG_RE.sub("", (ln or "").strip())
        t = re.sub(r"\s+", " ", t).strip()
        if t:
            cleaned.append(t)
    if not cleaned:
        return "", None
    if len(cleaned) == 1:
        only = cleaned[0]
        if line_is_cjk_dominant(only) and not line_is_latin_dominant(only):
            return "", only
        return only, None

    en_parts: list[str] = []
    zh_parts: list[str] = []
    for ln in cleaned:
        if line_is_cjk_dominant(ln):
            zh_parts.append(ln)
        else:
            en_parts.append(ln)

    # If classification failed (all one side), fall back: first line EN, rest ZH when CJK present
    if not zh_parts and any(_cjk_count(x) for x in cleaned[1:]):
        en_parts = [cleaned[0]]
        zh_parts = cleaned[1:]
    if not en_parts and zh_parts and any(line_is_latin_dominant(x) for x in cleaned):
        en_parts = [x for x in cleaned if line_is_latin_dominant(x)]
        zh_parts = [x for x in cleaned if line_is_cjk_dominant(x)]

    en = " ".join(en_parts).strip()
    zh = " ".join(zh_parts).strip() or None
    if not en and zh:
        # Pure Chinese cue — keep as EN empty is useless; leave text as-is for transcript
        return " ".join(cleaned), None
    return en or " ".join(cleaned), zh


def parse_srt_cues_raw(path: Path) -> list[dict]:
    """Parse SRT into [{start, end, lines: [str]}, ...] preserving line breaks."""
    if not path.is_file():
        return []
    raw = _read_text_utf8(path)
    blocks = re.split(r"\n\s*\n", raw.strip())
    cues: list[dict] = []
    for block in blocks:
        lines = [ln.strip("\ufeff") for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        i = 1 if lines[0].isdigit() else 0
        if i >= len(lines):
            continue
        m = _SRT_TS_LINE.search(lines[i])
        if not m:
            continue
        text_lines = [ln.strip() for ln in lines[i + 1 :] if ln.strip()]
        if not text_lines:
            continue
        cues.append(
            {
                "start": round(_parse_srt_ts(m.group("a")), 3),
                "end": round(_parse_srt_ts(m.group("b")), 3),
                "lines": text_lines,
            }
        )
    return cues


def cue_looks_bilingual(lines: list[str]) -> bool:
    if len(lines) < 2:
        return False
    has_latin = any(line_is_latin_dominant(x) or _latin_count(x) >= 2 for x in lines)
    has_cjk = any(line_is_cjk_dominant(x) for x in lines)
    return has_latin and has_cjk


def extract_bilingual_from_srt(path: Path) -> tuple[list[dict], list[dict], bool]:
    """From one SRT, return (en_segments, zh_map_items, changed).

    en_segments: [{start, end, text}]
    zh_map_items: [{segment_id, text_zh}]
    changed: True if any cue was split (EN rewritten)
    """
    cues = parse_srt_cues_raw(path)
    en_segs: list[dict] = []
    zh_items: list[dict] = []
    changed = False
    bilingual_hits = 0
    for cue in cues:
        lines = cue["lines"]
        if cue_looks_bilingual(lines):
            en, zh = split_bilingual_lines(lines)
            bilingual_hits += 1
            text = en or " ".join(lines)
            if zh:
                changed = True
        else:
            zh = None
            text = _SRT_TAG_RE.sub("", " ".join(lines))
            text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        en_segs.append({"start": cue["start"], "end": cue["end"], "text": text})
        if zh:
            zh_items.append({"segment_id": len(en_segs), "text_zh": zh})
    # Only treat as bilingual file if enough cues actually split
    if bilingual_hits < max(1, len(cues) // 10) and bilingual_hits < 3:
        if bilingual_hits == 0:
            return parse_srt_segments(path), [], False
    return en_segs, zh_items, changed


def match_zh_to_en(
    en_segs: list[dict],
    zh_segs: list[dict],
    *,
    tol: float = 0.75,
) -> list[dict]:
    """Map ZH cues onto EN cues by timing. Returns [{segment_id, text_zh}].

    - Equal count + similar starts: 1:1 by index
    - Else: for each EN, pick ZH with best overlap / closest start within tol
    """
    if not en_segs or not zh_segs:
        return []

    # Fast path: same length and roughly aligned starts
    if len(en_segs) == len(zh_segs):
        aligned = True
        for a, b in zip(en_segs, zh_segs):
            if abs(float(a.get("start", 0)) - float(b.get("start", 0))) > max(tol, 1.5):
                aligned = False
                break
        if aligned:
            out = []
            for i, z in enumerate(zh_segs, start=1):
                text = (z.get("text") or "").strip()
                if text:
                    out.append({"segment_id": i, "text_zh": text})
            return out

    used: set[int] = set()
    out: list[dict] = []
    for i, en in enumerate(en_segs, start=1):
        es, ee = float(en.get("start", 0)), float(en.get("end", 0))
        best_j = -1
        best_score = -1.0
        for j, zh in enumerate(zh_segs):
            if j in used:
                continue
            zs, ze = float(zh.get("start", 0)), float(zh.get("end", 0))
            overlap = max(0.0, min(ee, ze) - max(es, zs))
            start_delta = abs(es - zs)
            if overlap <= 0 and start_delta > tol * 2:
                continue
            # Prefer overlap; break ties with closer start
            score = overlap * 10.0 - start_delta
            if score > best_score:
                best_score = score
                best_j = j
        if best_j < 0:
            continue
        # Require some plausibility
        zh = zh_segs[best_j]
        zs, ze = float(zh.get("start", 0)), float(zh.get("end", 0))
        overlap = max(0.0, min(ee, ze) - max(es, zs))
        if overlap <= 0 and abs(es - zs) > tol * 2:
            continue
        text = (zh.get("text") or "").strip()
        if not text:
            continue
        used.add(best_j)
        out.append({"segment_id": i, "text_zh": text})
    return out


def _write_en_srt_and_refresh(lesson_id: str, en_segs: list[dict]) -> None:
    meta = load_lesson(lesson_id)
    if not meta:
        return
    dest = lesson_dir(lesson_id)
    srt_path = dest / meta.get("subtitle", "subtitle.srt")
    srt_path.write_text(segments_to_srt(en_segs), encoding="utf-8")
    write_transcript_exports(
        dest,
        title=meta.get("title") or meta.get("english_title") or lesson_id,
        language=meta.get("language") or "en",
        duration=meta.get("duration_sec"),
        srt_path=srt_path,
    )


def _find_bin(name: str) -> Path | None:
    which = shutil.which(name)
    return Path(which).resolve() if which else None


def list_embedded_subtitle_streams(video: Path) -> list[dict]:
    """Return subtitle stream descriptors via ffprobe (empty if none / unavailable)."""
    ffprobe = _find_bin("ffprobe")
    if not ffprobe or not Path(video).is_file():
        return []
    try:
        proc = subprocess.run(
            [
                str(ffprobe),
                "-hide_banner",
                "-v",
                "error",
                "-select_streams",
                "s",
                "-show_entries",
                "stream=index,codec_name,codec_type:stream_tags=language,title",
                "-of",
                "json",
                str(video),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0 or not (proc.stdout or "").strip():
        return []
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    out: list[dict] = []
    for i, stream in enumerate(data.get("streams") or []):
        if not isinstance(stream, dict):
            continue
        tags = stream.get("tags") or {}
        if not isinstance(tags, dict):
            tags = {}
        lang = str(tags.get("language") or tags.get("LANGUAGE") or "").strip().lower()
        title = str(tags.get("title") or "").strip()
        out.append(
            {
                "index": int(stream.get("index", -1)),
                "relative": i,  # 0-based among subtitle streams (for -map 0:s:N)
                "codec": stream.get("codec_name"),
                "language": lang,
                "title": title,
            }
        )
    return out


def _lang_is_zh(lang: str, title: str = "") -> bool:
    blob = f"{lang} {title}".lower()
    if any(t in blob for t in ("chinese", "中文", "简体", "繁体", "普通话")):
        return True
    return lang in _ZH_LANG_TAGS or lang.startswith("zh")


def _lang_is_en(lang: str, title: str = "") -> bool:
    blob = f"{lang} {title}".lower()
    if "english" in blob:
        return True
    return lang in _EN_LANG_TAGS


def extract_embedded_srt(video: Path, relative_sub_index: int, out_srt: Path) -> bool:
    """Extract one embedded subtitle stream to SRT via ffmpeg. Returns True on success."""
    ffmpeg = _find_bin("ffmpeg")
    if not ffmpeg or not Path(video).is_file():
        return False
    out_srt.parent.mkdir(parents=True, exist_ok=True)
    try:
        if out_srt.exists():
            out_srt.unlink()
    except OSError:
        pass
    try:
        proc = subprocess.run(
            [
                str(ffmpeg),
                "-hide_banner",
                "-y",
                "-i",
                str(video),
                "-map",
                f"0:s:{int(relative_sub_index)}",
                str(out_srt),
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0 and out_srt.is_file() and out_srt.stat().st_size > 0


def try_extract_embedded_zh_srt(lesson_id: str) -> Path | None:
    """If lesson video has a Chinese subtitle stream, extract to subtitle.embedded.zh.srt."""
    meta = load_lesson(lesson_id)
    if not meta:
        return None
    dest = lesson_dir(lesson_id)
    video = dest / meta.get("video", "video.mp4")
    streams = list_embedded_subtitle_streams(video)
    if not streams:
        return None
    zh_streams = [s for s in streams if _lang_is_zh(s.get("language") or "", s.get("title") or "")]
    pick = zh_streams[0] if zh_streams else None
    if pick is None and len(streams) == 1:
        # Single unlabeled stream: only use if content looks CJK after extract
        pick = streams[0]
    if pick is None:
        return None
    out = dest / "subtitle.embedded.zh.srt"
    if not extract_embedded_srt(video, int(pick["relative"]), out):
        return None
    # Reject if clearly not Chinese
    sample = parse_srt_cues_raw(out)[:8]
    joined = " ".join(" ".join(c.get("lines") or []) for c in sample)
    if pick in zh_streams or _cjk_count(joined) >= 4:
        return out
    try:
        out.unlink(missing_ok=True)
    except OSError:
        pass
    return None


def apply_local_zh_for_lesson(
    lesson_id: str,
    *,
    srt_zh_path: Path | None = None,
) -> dict:
    """Populate translations_zh.json from local SRTs. Never calls cloud APIs.

    - If srt_zh_path given: match against lesson English subtitle.srt
    - Else: try bilingual split on the lesson's subtitle.srt
    - Else: try Chinese embedded subtitle stream via ffmpeg
    """
    meta = load_lesson(lesson_id)
    if not meta:
        return {"ok": False, "error": "Lesson not found", "count": 0}
    dest = lesson_dir(lesson_id)
    en_path = dest / meta.get("subtitle", "subtitle.srt")
    if not en_path.is_file():
        return {"ok": False, "error": "English SRT missing", "count": 0}

    zh_items: list[dict] = []
    mode = "none"
    embedded_streams: list[dict] = []

    if srt_zh_path and Path(srt_zh_path).is_file():
        en_segs = parse_srt_segments(en_path)
        zh_raw = parse_srt_cues_raw(Path(srt_zh_path))
        # Prefer CJK text from ZH file; if a cue is bilingual, take ZH line
        zh_segs = []
        for cue in zh_raw:
            _en_part, zh_part = split_bilingual_lines(cue["lines"])
            joined = _SRT_TAG_RE.sub("", " ".join(cue["lines"]))
            joined = re.sub(r"\s+", " ", joined).strip()
            if zh_part:
                text = zh_part
            elif line_is_cjk_dominant(joined) or _cjk_count(joined) >= 2:
                text = joined
            else:
                text = joined
            if text:
                zh_segs.append({"start": cue["start"], "end": cue["end"], "text": text})
        zh_items = match_zh_to_en(en_segs, zh_segs)
        mode = "dual_srt"
    else:
        en_segs, zh_items, changed = extract_bilingual_from_srt(en_path)
        if changed and zh_items:
            _write_en_srt_and_refresh(lesson_id, en_segs)
            mode = "bilingual_srt"
        elif zh_items:
            mode = "bilingual_partial"

        if not zh_items:
            video = dest / meta.get("video", "video.mp4")
            embedded_streams = list_embedded_subtitle_streams(video)
            emb = try_extract_embedded_zh_srt(lesson_id)
            if emb and emb.is_file():
                en_segs = parse_srt_segments(en_path)
                zh_raw = parse_srt_cues_raw(emb)
                zh_segs = []
                for cue in zh_raw:
                    joined = _SRT_TAG_RE.sub("", " ".join(cue["lines"]))
                    joined = re.sub(r"\s+", " ", joined).strip()
                    if joined:
                        zh_segs.append(
                            {"start": cue["start"], "end": cue["end"], "text": joined}
                        )
                zh_items = match_zh_to_en(en_segs, zh_segs)
                if zh_items:
                    mode = "embedded_zh"

    if zh_items:
        save_translations_zh(lesson_id, zh_items)
        # Also keep a readable copy for users who open the folder
        try:
            zh_srt_lines: list[dict] = []
            en_segs = parse_srt_segments(en_path)
            by_id = {int(x["segment_id"]): x["text_zh"] for x in zh_items}
            for i, seg in enumerate(en_segs, start=1):
                if i not in by_id:
                    continue
                zh_srt_lines.append(
                    {"start": seg["start"], "end": seg["end"], "text": by_id[i]}
                )
            if zh_srt_lines:
                (dest / "subtitle.zh.srt").write_text(
                    segments_to_srt(zh_srt_lines), encoding="utf-8"
                )
        except OSError:
            pass

    if mode == "none" and not embedded_streams:
        video = dest / meta.get("video", "video.mp4")
        embedded_streams = list_embedded_subtitle_streams(video)

    return {
        "ok": True,
        "count": len(zh_items),
        "mode": mode,
        "embedded_streams": embedded_streams,
    }
