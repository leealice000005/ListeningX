"""Per-segment Chinese subtitles sidecar (translations_zh.json).

Sources:
  - bilingual / dual SRT import (local files)
  - on-demand single-sentence Ollama/qwen3:30b (localhost only)

No cloud translation APIs.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from .lessons import lesson_dir, load_lesson, parse_srt_segments
from .ollama_zh import OllamaTranslateError, ollama_status, translate_english_to_zh

FILE_NAME = "translations_zh.json"


def load_translations_zh(lesson_id: str) -> list[dict]:
    """Return [{segment_id, text_zh}, ...]. Missing file → []."""
    path = lesson_dir(lesson_id) / FILE_NAME
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    raw = data.get("translations", data if isinstance(data, list) else [])
    out: list[dict] = []
    seen: set[int] = set()
    if isinstance(raw, dict):
        items = [{"segment_id": k, "text_zh": v} for k, v in raw.items()]
    elif isinstance(raw, list):
        items = raw
    else:
        items = []
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            sid = int(item.get("segment_id"))
        except (TypeError, ValueError):
            continue
        zh = item.get("text_zh", item.get("zh", item.get("text", "")))
        if not isinstance(zh, str):
            continue
        zh = zh.strip()
        if not zh or sid in seen:
            continue
        seen.add(sid)
        out.append({"segment_id": sid, "text_zh": zh})
    return out


def save_translations_zh(lesson_id: str, translations: list[dict]) -> None:
    path = lesson_dir(lesson_id) / FILE_NAME
    cleaned = []
    for item in translations:
        try:
            sid = int(item["segment_id"])
        except (KeyError, TypeError, ValueError):
            continue
        zh = (item.get("text_zh") or "").strip()
        if not zh:
            continue
        cleaned.append({"segment_id": sid, "text_zh": zh})
    cleaned.sort(key=lambda x: x["segment_id"])
    path.write_text(
        json.dumps(
            {"language": "zh", "source": "en", "translations": cleaned},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def merge_translations_zh(lesson_id: str, updates: list[dict]) -> list[dict]:
    by_id: dict[int, str] = {
        int(t["segment_id"]): t["text_zh"] for t in load_translations_zh(lesson_id)
    }
    for item in updates:
        try:
            sid = int(item["segment_id"])
        except (KeyError, TypeError, ValueError):
            continue
        zh = item.get("text_zh", item.get("zh", ""))
        if not isinstance(zh, str):
            continue
        zh = zh.strip()
        if not zh:
            by_id.pop(sid, None)
            continue
        if len(zh) > 20_000:
            continue
        by_id[sid] = zh
    merged = [{"segment_id": sid, "text_zh": zh} for sid, zh in sorted(by_id.items())]
    save_translations_zh(lesson_id, merged)
    return load_translations_zh(lesson_id)


def _load_edit_texts(lesson_id: str) -> dict[int, str]:
    """Optional edited plain text from transcript_edits.json → {segment_id: text}."""
    path = lesson_dir(lesson_id) / "transcript_edits.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    raw = data.get("edits", [])
    out: dict[int, str] = {}
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            sid = int(item.get("segment_id"))
        except (TypeError, ValueError):
            continue
        text = item.get("edited_text")
        if isinstance(text, str) and text.strip():
            out[sid] = text.strip()
    return out


def segments_for_translate(lesson_id: str) -> list[dict]:
    """[{id, start, end, text}] using SRT + optional transcript edits + merge layout."""
    meta = load_lesson(lesson_id)
    if not meta:
        return []
    srt = lesson_dir(lesson_id) / meta.get("subtitle", "subtitle.srt")
    if not srt.is_file():
        return []
    segs = parse_srt_segments(srt)
    edits = _load_edit_texts(lesson_id)
    out = []
    for i, seg in enumerate(segs, start=1):
        text = edits.get(i) or (seg.get("text") or "")
        out.append(
            {
                "id": i,
                "start": seg.get("start", 0),
                "end": seg.get("end", 0),
                "text": text,
            }
        )
    try:
        from .segment_merge import apply_segment_layout

        out = apply_segment_layout(lesson_id, out)
    except Exception:
        pass
    return out


def generate_translations_zh_for_lesson(
    lesson_id: str,
    *,
    segment_ids: list[int] | None = None,
    force: bool = False,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Batch/cloud generate disabled — use per-sentence /translations/translate."""
    void = (segment_ids, force, on_progress)
    _ = void
    return {
        "ok": False,
        "skipped": True,
        "reason": "per_sentence_only",
        "error": "请点击单句「中文」按需翻译（不支持整课批量）",
        "translations": load_translations_zh(lesson_id),
    }


def maybe_translate_new_lesson(lesson_id: str, *, on_progress: Callable[[int, int], None] | None = None) -> dict:
    """No-op: do not auto-translate after import."""
    _ = on_progress
    return {"ok": False, "skipped": True, "reason": "per_sentence_only", "lesson_id": lesson_id}


def resolve_segment_english(lesson_id: str, segment_id: int, text: str | None = None) -> str:
    """Prefer caller-provided current display text; else edits → SRT."""
    if isinstance(text, str) and text.strip():
        return text.strip()
    for seg in segments_for_translate(lesson_id):
        if int(seg["id"]) == int(segment_id):
            return str(seg.get("text") or "").strip()
    return ""


def translate_one_segment(
    lesson_id: str,
    segment_id: int,
    *,
    text: str | None = None,
    force: bool = False,
) -> dict:
    """Translate one segment with local Ollama and persist to translations_zh.json."""
    if not load_lesson(lesson_id):
        return {"ok": False, "error": "Lesson not found", "code": "not_found"}

    existing = {
        int(t["segment_id"]): t["text_zh"] for t in load_translations_zh(lesson_id)
    }
    if not force and segment_id in existing and existing[segment_id].strip():
        return {
            "ok": True,
            "cached": True,
            "segment_id": segment_id,
            "text_zh": existing[segment_id],
            "translations": load_translations_zh(lesson_id),
        }

    english = resolve_segment_english(lesson_id, segment_id, text)
    if not english:
        return {"ok": False, "error": "没有可翻译的英文", "code": "empty", "segment_id": segment_id}

    print(
        f"[ZH translate backend] segment_id={segment_id} "
        f"source_text_length={len(english)} source_text={english!r}",
        flush=True,
    )

    try:
        zh = translate_english_to_zh(english)
    except OllamaTranslateError as exc:
        return {
            "ok": False,
            "error": str(exc),
            "code": getattr(exc, "code", "error"),
            "segment_id": segment_id,
        }

    print(
        f"[TRANSLATE] segment_id={segment_id} zh_length={len(zh)} text_zh={zh!r}",
        flush=True,
    )

    merge_translations_zh(lesson_id, [{"segment_id": segment_id, "text_zh": zh}])
    return {
        "ok": True,
        "cached": False,
        "segment_id": segment_id,
        "text_zh": zh,
        "source_text": english,
        "source_text_length": len(english),
        "model": "qwen3:30b",
        "translations": load_translations_zh(lesson_id),
    }


def local_zh_status(lesson_id: str | None = None) -> dict:
    """Status for GET /translations — local Ollama on-demand translate."""
    count = len(load_translations_zh(lesson_id)) if lesson_id else 0
    oll = ollama_status()
    return {
        "available": oll.get("available", False),
        "generation_enabled": oll.get("generation_enabled", False),
        "source": "ollama-local",
        "local_count": count,
        "provider": "ollama-local",
        "needs_network": False,
        "model": oll.get("model"),
        "ollama": oll,
    }
