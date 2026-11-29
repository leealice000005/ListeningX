"""Lesson library: create / list / load local BBC listening lessons."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
LESSONS_DIR = ROOT / "data" / "lessons"

_SLUG_RE = re.compile(r"[^a-z0-9]+")
UNCATEGORIZED_ID = "uncategorized"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(text: str, *, max_len: int = 60) -> str:
    s = text.strip().lower()
    s = _SLUG_RE.sub("-", s).strip("-")
    if not s:
        s = "lesson"
    return s[:max_len].rstrip("-")


def unique_lesson_id(base: str) -> str:
    LESSONS_DIR.mkdir(parents=True, exist_ok=True)
    candidate = base
    n = 2
    while (LESSONS_DIR / candidate).exists():
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def lesson_dir(lesson_id: str) -> Path:
    return LESSONS_DIR / lesson_id


def display_title(meta: dict) -> str:
    en = (meta.get("english_title") or "").strip()
    zh = (meta.get("chinese_title") or "").strip()
    if en:
        return en
    if zh:
        return zh
    return (meta.get("title") or meta.get("lesson_id") or "Untitled").strip()


def _probe_duration_sec(video: Path) -> float | None:
    if not video.is_file() and not video.is_symlink():
        return None
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video),
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode == 0:
            val = float((proc.stdout or "").strip())
            if val == val and val > 0:
                return round(val, 1)
    except Exception:
        return None
    return None


def _duration_from_srt(srt: Path) -> float | None:
    if not srt.is_file():
        return None
    try:
        raw = srt.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        text = raw.decode("utf-8", errors="replace")
    except OSError:
        return None
    times = re.findall(
        r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})",
        text,
    )
    if not times:
        return None
    h, m, s, ms = (
        int(times[-1][4]),
        int(times[-1][5]),
        int(times[-1][6]),
        int(times[-1][7].ljust(3, "0")[:3]),
    )
    return round(h * 3600 + m * 60 + s + ms / 1000.0, 1)


def format_duration_label(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    total = max(0, int(round(seconds)))
    m, s = divmod(total, 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def format_added_label(created_at: str | None) -> str:
    if not created_at:
        return ""
    raw = created_at.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return created_at[:10]
    months = (
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    )
    return f"Added {months[dt.month - 1]} {dt.day}"


def normalize_lesson_meta(lesson_id: str, meta: dict, *, persist: bool = True) -> dict:
    """Ensure category_id / bilingual titles exist (migration-safe)."""
    data = dict(meta)
    data["lesson_id"] = lesson_id
    changed = False

    if not data.get("category_id"):
        data["category_id"] = UNCATEGORIZED_ID
        changed = True

    legacy = (data.get("title") or "").strip()
    en = data.get("english_title")
    zh = data.get("chinese_title")

    if en is None:
        data["english_title"] = legacy
        changed = True
    else:
        data["english_title"] = str(en).strip()

    if zh is None:
        data["chinese_title"] = ""
        changed = True
    else:
        data["chinese_title"] = str(zh).strip()

    disp = display_title(data)
    if (data.get("title") or "").strip() != disp:
        data["title"] = disp
        changed = True

    if data.get("duration_sec") is None:
        d = lesson_dir(lesson_id)
        video = d / data.get("video", "video.mp4")
        srt = d / data.get("subtitle", "subtitle.srt")
        dur = _probe_duration_sec(video) or _duration_from_srt(srt)
        if dur is not None:
            data["duration_sec"] = dur
            changed = True

    if persist and changed:
        save_lesson(lesson_id, data)
    return data


def load_lesson(lesson_id: str) -> dict | None:
    path = lesson_dir(lesson_id) / "lesson.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return normalize_lesson_meta(lesson_id, data, persist=True)


def save_lesson(lesson_id: str, data: dict) -> Path:
    d = lesson_dir(lesson_id)
    d.mkdir(parents=True, exist_ok=True)
    path = d / "lesson.json"
    payload = dict(data)
    payload["lesson_id"] = lesson_id
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def list_lessons(*, category_id: str | None = None) -> list[dict]:
    LESSONS_DIR.mkdir(parents=True, exist_ok=True)
    out: list[dict] = []
    for child in sorted(LESSONS_DIR.iterdir(), key=lambda p: p.name):
        if not child.is_dir():
            continue
        meta = load_lesson(child.name)
        if not meta:
            continue
        if category_id and meta.get("category_id") != category_id:
            continue
        video = child / meta.get("video", "video.mp4")
        srt = child / meta.get("subtitle", "subtitle.srt")
        seg_count = 0
        if srt.is_file():
            raw = srt.read_bytes()
            if raw.startswith(b"\xef\xbb\xbf"):
                raw = raw[3:]
            text = raw.decode("utf-8", errors="replace")
            seg_count = len(re.findall(r"-->", text))
        duration_sec = meta.get("duration_sec")
        out.append(
            {
                "lesson_id": child.name,
                "title": display_title(meta),
                "english_title": meta.get("english_title") or "",
                "chinese_title": meta.get("chinese_title") or "",
                "category_id": meta.get("category_id") or UNCATEGORIZED_ID,
                "created_at": meta.get("created_at"),
                "added_label": format_added_label(meta.get("created_at")),
                "duration_sec": duration_sec,
                "duration_label": format_duration_label(
                    float(duration_sec) if duration_sec is not None else None
                ),
                "source_video_name": meta.get("source_video_name"),
                "source_srt_name": meta.get("source_srt_name"),
                "has_video": video.exists(),
                "media_kind": meta.get("media_kind") or (
                    "audio"
                    if str(meta.get("video") or "").startswith("audio")
                    else "video"
                ),
                "has_subtitle": srt.exists(),
                "segment_count": seg_count,
                "has_reporting_moves": (child / "reporting_moves.json").is_file(),
                "has_visual_cues": (child / "visual_cues.json").is_file(),
                "has_flashcards": (child / "flashcards.json").is_file(),
            }
        )
    out.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return out


def move_lessons_to_category(from_category_id: str, to_category_id: str) -> int:
    moved = 0
    for lesson in list_lessons(category_id=from_category_id):
        meta = load_lesson(lesson["lesson_id"])
        if not meta:
            continue
        meta["category_id"] = to_category_id
        save_lesson(lesson["lesson_id"], meta)
        moved += 1
    return moved


def update_lesson(
    lesson_id: str,
    *,
    english_title: str | None = None,
    chinese_title: str | None = None,
    category_id: str | None = None,
) -> dict:
    meta = load_lesson(lesson_id)
    if not meta:
        raise FileNotFoundError("Lesson not found")

    if english_title is not None:
        meta["english_title"] = str(english_title).strip()
    if chinese_title is not None:
        meta["chinese_title"] = str(chinese_title).strip()
    if category_id is not None:
        meta["category_id"] = str(category_id).strip() or UNCATEGORIZED_ID

    meta["title"] = display_title(meta)
    if not (meta.get("english_title") or "").strip() and not (meta.get("chinese_title") or "").strip():
        raise ValueError("At least one title is required")

    save_lesson(lesson_id, meta)
    return meta


def delete_lesson(lesson_id: str) -> None:
    """Remove lesson folder. Symlinked originals are left untouched."""
    d = lesson_dir(lesson_id)
    if not d.is_dir():
        raise FileNotFoundError("Lesson not found")
    shutil.rmtree(d)


def title_from_filename(name: str) -> str:
    stem = Path(name).stem
    stem = re.sub(r"\s*\(transcribed on .+\)\s*$", "", stem, flags=re.I)
    stem = re.sub(r"\s*\[[^\]]+\]\s*$", "", stem).strip()
    stem = stem.replace("_", " ").replace("-", " ")
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem or "Untitled Lesson"


def stems_match(a: str, b: str) -> bool:
    def norm(name: str) -> str:
        s = Path(name).stem.lower()
        s = re.sub(r"\s*\(transcribed on .+\)\s*$", "", s)
        s = re.sub(r"\s*\[[^\]]+\]\s*$", "", s)
        s = _SLUG_RE.sub("", s)
        return s

    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    return na == nb or na.startswith(nb) or nb.startswith(na)


_SRT_TS_LINE = re.compile(
    r"(?P<a>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(?P<b>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})"
)
_SRT_TAG_RE = re.compile(r"<[^>]+>")


def _read_text_utf8(path: Path) -> str:
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return raw.decode("utf-8", errors="replace")


def _parse_srt_ts(raw: str) -> float:
    raw = raw.strip().replace(",", ".")
    h, m, rest = raw.split(":")
    s, ms = rest.split(".")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000.0


def parse_srt_segments(path: Path) -> list[dict]:
    """Parse SRT into [{start, end, text}, ...] (UTF-8 tolerant)."""
    if not path.is_file():
        return []
    raw = _read_text_utf8(path)
    blocks = re.split(r"\n\s*\n", raw.strip())
    segments: list[dict] = []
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
        text = _SRT_TAG_RE.sub("", " ".join(lines[i + 1 :]))
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        segments.append(
            {
                "start": round(_parse_srt_ts(m.group("a")), 3),
                "end": round(_parse_srt_ts(m.group("b")), 3),
                "text": text,
            }
        )
    return segments


def infer_export_language(language: str | None, segments: list[dict]) -> str:
    """Map job language (or SRT content) to a file suffix code: en/zh/ja/ko."""
    code = (language or "").strip().lower()
    if code in ("en", "zh", "ja", "ko"):
        return code
    if code in ("chinese", "cmn", "yue"):
        return "zh"
    if code in ("english",):
        return "en"
    if code in ("japanese",):
        return "ja"
    if code in ("korean",):
        return "ko"
    blob = " ".join(s.get("text") or "" for s in segments)
    if re.search(r"[\u3040-\u30ff]", blob):
        return "ja"
    if re.search(r"[\uac00-\ud7af]", blob):
        return "ko"
    cjk = len(re.findall(r"[\u4e00-\u9fff]", blob))
    latin = len(re.findall(r"[A-Za-z]", blob))
    if cjk >= 10 and cjk >= latin * 0.25:
        return "zh"
    return "en"


def format_srt_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(float(seconds) * 1000)))
    ms = total_ms % 1000
    total_s = total_ms // 1000
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def segments_to_srt(segments: list[dict]) -> str:
    lines: list[str] = []
    for i, seg in enumerate(segments, start=1):
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        lines.append(str(i))
        lines.append(
            f"{format_srt_timestamp(seg.get('start', 0))} --> {format_srt_timestamp(seg.get('end', 0))}"
        )
        lines.append(text)
        lines.append("")
    return "\n".join(lines).rstrip() + ("\n" if lines else "")


def segments_to_txt(segments: list[dict]) -> str:
    """Plain transcript: one cue per line, no indices/timestamps."""
    rows = [(seg.get("text") or "").strip() for seg in segments]
    rows = [r for r in rows if r]
    return "\n".join(rows) + ("\n" if rows else "")


def write_transcript_exports(
    dest: Path,
    *,
    title: str,
    language: str | None,
    duration: float | None,
    srt_path: Path | None = None,
) -> dict:
    """Write subtitle.srt companions: transcript.txt/json + language-tagged copies."""
    dest = Path(dest)
    srt_path = Path(srt_path) if srt_path else dest / "subtitle.srt"
    if not srt_path.is_file():
        raise FileNotFoundError(f"SRT not found: {srt_path}")

    # Ensure canonical subtitle.srt is UTF-8 clean.
    srt_text = _read_text_utf8(srt_path)
    canonical = dest / "subtitle.srt"
    if srt_path.resolve() != canonical.resolve():
        canonical.write_text(srt_text, encoding="utf-8")
    else:
        canonical.write_text(srt_text, encoding="utf-8")

    segments = parse_srt_segments(canonical)
    lang = infer_export_language(language, segments)
    if duration is None and segments:
        duration = float(segments[-1].get("end") or 0)

    txt_body = segments_to_txt(segments)
    (dest / "transcript.txt").write_text(txt_body, encoding="utf-8")

    payload = {
        "title": title,
        "language": lang,
        "duration": round(float(duration), 3) if duration is not None else None,
        "segments": [
            {
                "start": seg["start"],
                "end": seg["end"],
                "text": seg["text"],
            }
            for seg in segments
        ],
    }
    (dest / "transcript.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Language-tagged copies (Chinese → .zh, English → .en, …)
    (dest / f"subtitle.{lang}.srt").write_text(srt_text, encoding="utf-8")
    (dest / f"transcript.{lang}.txt").write_text(txt_body, encoding="utf-8")

    return {
        "language": lang,
        "segment_count": len(segments),
        "files": [
            "subtitle.srt",
            "transcript.txt",
            "transcript.json",
            f"subtitle.{lang}.srt",
            f"transcript.{lang}.txt",
        ],
    }


def ensure_transcript_exports(lesson_id: str, meta: dict | None = None) -> dict:
    """Create export files if missing (for older lessons)."""
    meta = meta or load_lesson(lesson_id) or {}
    dest = lesson_dir(lesson_id)
    srt = dest / meta.get("subtitle", "subtitle.srt")
    segments = parse_srt_segments(srt) if srt.is_file() else []
    lang = infer_export_language(meta.get("language"), segments)
    needed = [
        "transcript.txt",
        "transcript.json",
        f"subtitle.{lang}.srt",
        f"transcript.{lang}.txt",
    ]
    if srt.is_file() and all((dest / name).is_file() for name in needed):
        if meta.get("language") != lang:
            meta = dict(meta)
            meta["language"] = lang
            save_lesson(lesson_id, meta)
        return {"language": lang, "segment_count": len(segments), "files": []}
    info = write_transcript_exports(
        dest,
        title=display_title(meta) if meta else lesson_id,
        language=meta.get("language") or lang,
        duration=meta.get("duration_sec"),
        srt_path=srt,
    )
    if meta.get("language") != info.get("language"):
        meta = dict(meta)
        meta["language"] = info.get("language")
        meta.setdefault("transcript_txt", "transcript.txt")
        meta.setdefault("transcript_json", "transcript.json")
        save_lesson(lesson_id, meta)
    return info


def create_lesson_from_files(
    *,
    video_src: Path,
    srt_src: Path,
    title: str | None = None,
    english_title: str | None = None,
    chinese_title: str | None = None,
    category_id: str | None = None,
    language: str | None = None,
    copy_video: bool = True,
    source_video_path: str | None = None,
    media_kind: str | None = None,
) -> dict:
    """Create lesson folder; copy (or symlink) video/audio + copy srt + transcript exports."""
    video_src = Path(video_src)
    srt_src = Path(srt_src)
    if not video_src.is_file():
        raise FileNotFoundError(f"Video not found: {video_src}")
    if not srt_src.is_file():
        raise FileNotFoundError(f"SRT not found: {srt_src}")

    en = (english_title if english_title is not None else title)
    en = (en or title_from_filename(video_src.name)).strip()
    zh = (chinese_title or "").strip()
    cat = (category_id or UNCATEGORIZED_ID).strip() or UNCATEGORIZED_ID

    display = en or zh or "Untitled"
    lesson_id = unique_lesson_id(slugify(display))
    dest = lesson_dir(lesson_id)
    dest.mkdir(parents=True, exist_ok=False)

    audio_exts = {".mp3", ".m4a", ".wav", ".ogg", ".aac", ".flac"}
    kind = (media_kind or "").strip().lower()
    if kind not in {"audio", "video"}:
        kind = "audio" if video_src.suffix.lower() in audio_exts else "video"
    if kind == "audio":
        media_name = f"audio{video_src.suffix.lower() or '.mp3'}"
    else:
        media_name = "video.mp4"
    video_dest = dest / media_name
    srt_dest = dest / "subtitle.srt"

    if copy_video:
        shutil.copy2(video_src, video_dest)
    else:
        if video_dest.exists() or video_dest.is_symlink():
            video_dest.unlink()
        video_dest.symlink_to(video_src.resolve())

    shutil.copy2(srt_src, srt_dest)
    # Sanitize invalid UTF-8 that whisper-cli occasionally emits for Chinese.
    try:
        raw = srt_dest.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        srt_dest.write_text(raw.decode("utf-8", errors="replace"), encoding="utf-8")
    except OSError:
        pass

    duration_sec = _probe_duration_sec(video_dest) or _duration_from_srt(srt_dest)

    export_info = write_transcript_exports(
        dest,
        title=display,
        language=language,
        duration=duration_sec,
        srt_path=srt_dest,
    )

    meta = {
        "lesson_id": lesson_id,
        "title": display,
        "english_title": en,
        "chinese_title": zh,
        "category_id": cat,
        "language": export_info.get("language") or language or "en",
        "video": media_name,
        "media_kind": kind,
        "subtitle": "subtitle.srt",
        "transcript_txt": "transcript.txt",
        "transcript_json": "transcript.json",
        "created_at": utc_now_iso(),
        "source_video_name": video_src.name,
        "source_srt_name": srt_src.name,
        "video_storage": "copy" if copy_video else "symlink",
    }
    if duration_sec is not None:
        meta["duration_sec"] = duration_sec
    if source_video_path:
        meta["source_video_path"] = source_video_path
    save_lesson(lesson_id, meta)
    return meta


def ensure_default_thailand_lesson() -> dict | None:
    """Workouts stay on the user's machine. Nothing is bundled."""
    LESSONS_DIR.mkdir(parents=True, exist_ok=True)
    return None
