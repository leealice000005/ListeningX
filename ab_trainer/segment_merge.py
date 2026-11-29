"""Merge adjacent transcript cues without renumbering stable segment_ids.

SRT on disk stays the cue source. Merged cues are tracked in segment_layout.json:
  - keep_id retains the first cue's segment_id
  - absorb_id is hidden from the active list
  - display_index (1..N) is computed from visible order for the UI
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .lessons import lesson_dir, load_lesson
from .translations_zh import load_translations_zh, merge_translations_zh

LAYOUT_FILE = "segment_layout.json"


def _layout_path(lesson_id: str) -> Path:
    return lesson_dir(lesson_id) / LAYOUT_FILE


def load_layout(lesson_id: str) -> dict:
    path = _layout_path(lesson_id)
    if not path.is_file():
        return {"version": 1, "hidden_ids": [], "overrides": {}, "undo": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"version": 1, "hidden_ids": [], "overrides": {}, "undo": None}
    if not isinstance(data, dict):
        return {"version": 1, "hidden_ids": [], "overrides": {}, "undo": None}
    hidden = data.get("hidden_ids") or []
    try:
        hidden_ids = sorted({int(x) for x in hidden})
    except (TypeError, ValueError):
        hidden_ids = []
    overrides = data.get("overrides") if isinstance(data.get("overrides"), dict) else {}
    clean_overrides: dict[str, dict] = {}
    for k, v in overrides.items():
        if not isinstance(v, dict):
            continue
        try:
            key = str(int(k))
        except (TypeError, ValueError):
            continue
        entry: dict = {}
        if "start" in v:
            try:
                entry["start"] = float(v["start"])
            except (TypeError, ValueError):
                pass
        if "end" in v:
            try:
                entry["end"] = float(v["end"])
            except (TypeError, ValueError):
                pass
        if entry:
            clean_overrides[key] = entry
    undo = data.get("undo") if isinstance(data.get("undo"), dict) else None
    return {
        "version": 1,
        "hidden_ids": hidden_ids,
        "overrides": clean_overrides,
        "undo": undo,
    }


def save_layout(lesson_id: str, layout: dict) -> None:
    path = _layout_path(lesson_id)
    payload = {
        "version": 1,
        "hidden_ids": sorted({int(x) for x in (layout.get("hidden_ids") or [])}),
        "overrides": layout.get("overrides") or {},
        "undo": layout.get("undo"),
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def join_plain_sentences(left: str, right: str) -> str:
    """Join two English fragments with sensible spacing."""
    a = re.sub(r"\s+", " ", (left or "").strip())
    b = re.sub(r"\s+", " ", (right or "").strip())
    if not a:
        return b
    if not b:
        return a
    if a[-1] in "([{/-—":
        return a + b
    if b[0] in ",.;:!?)]}'\"":
        return a + b
    return a + " " + b


_TAG_RE = re.compile(r"<[^>]+>")


def _html_to_plain(html: str) -> str:
    text = _TAG_RE.sub("", html or "")
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def join_html_sentences(left_html: str | None, right_html: str | None, *, left_plain: str, right_plain: str) -> str | None:
    """Preserve rich HTML from both sides when present."""
    a = (left_html or "").strip()
    b = (right_html or "").strip()
    if not a and not b:
        return None
    if not a:
        # wrap plain left if only right has HTML
        a = _escape_html(left_plain) if left_plain else ""
    if not b:
        b = _escape_html(right_plain) if right_plain else ""
    if not a:
        return b or None
    if not b:
        return a or None
    plain_join = join_plain_sentences(_html_to_plain(a), _html_to_plain(b))
    a_plain = _html_to_plain(a)
    b_plain = _html_to_plain(b)
    if a_plain and b_plain and plain_join == a_plain + b_plain:
        return a.rstrip() + b.lstrip()
    return a.rstrip() + " " + b.lstrip()


def _escape_html(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def join_note_html(left: str | None, right: str | None) -> str:
    a = (left or "").strip()
    b = (right or "").strip()
    # Treat empty editor placeholders as empty
    for candidate in (a, b):
        pass
    def _empty(html: str) -> bool:
        plain = _html_to_plain(html)
        return not plain

    if a and _empty(a):
        a = ""
    if b and _empty(b):
        b = ""
    if not a:
        return b
    if not b:
        return a
    return a.rstrip() + "<br>" + b.lstrip()


def apply_segment_layout(lesson_id: str, segments: list[dict]) -> list[dict]:
    """Apply hidden/overrides to SRT+edit segments. Adds display_index."""
    layout = load_layout(lesson_id)
    hidden = set(int(x) for x in layout.get("hidden_ids") or [])
    overrides = layout.get("overrides") or {}
    out: list[dict] = []
    for seg in segments:
        sid = int(seg["id"])
        if sid in hidden:
            continue
        row = dict(seg)
        ov = overrides.get(str(sid))
        if isinstance(ov, dict):
            if "start" in ov:
                row["start"] = round(float(ov["start"]), 3)
            if "end" in ov:
                row["end"] = round(float(ov["end"]), 3)
        out.append(row)
    for i, row in enumerate(out, start=1):
        row["display_index"] = i
    return out


def can_undo_merge(lesson_id: str) -> bool:
    layout = load_layout(lesson_id)
    undo = layout.get("undo")
    return bool(isinstance(undo, dict) and undo.get("type") == "merge")


def _next_visible_id(segments: list[dict], keep_id: int) -> int | None:
    """Next cue after keep_id in the already layout-filtered list."""
    for i, seg in enumerate(segments):
        if int(seg["id"]) == int(keep_id):
            if i + 1 < len(segments):
                return int(segments[i + 1]["id"])
            return None
    return None


def merge_with_next(
    lesson_id: str,
    keep_id: int,
    *,
    load_notes,
    save_notes_merge,
    load_hand,
    save_hand_merge,
    upsert_edit,
    get_base_segments,
) -> dict:
    """Merge keep_id with the next visible cue. Returns result dict."""
    if not load_lesson(lesson_id):
        return {"ok": False, "error": "Lesson not found", "code": "not_found"}

    base = get_base_segments(lesson_id)  # SRT + transcript edits, not layout-filtered
    visible = apply_segment_layout(lesson_id, base)
    by_id = {int(s["id"]): s for s in base}

    keep = by_id.get(int(keep_id))
    if not keep:
        return {"ok": False, "error": "Segment not found", "code": "not_found"}

    absorb_id = _next_visible_id(visible, int(keep_id))
    if absorb_id is None:
        return {"ok": False, "error": "已经是最后一句", "code": "last"}

    absorb = by_id.get(int(absorb_id))
    if not absorb:
        return {"ok": False, "error": "下一句不存在", "code": "not_found"}

    # Handwriting safety
    hands = {int(p["segment_id"]): p for p in load_hand(lesson_id)}
    keep_hand = hands.get(int(keep_id))
    abs_hand = hands.get(int(absorb_id))
    keep_has = bool(keep_hand and (keep_hand.get("strokes") or []))
    abs_has = bool(abs_hand and (abs_hand.get("strokes") or []))
    if keep_has and abs_has:
        return {
            "ok": False,
            "error": "两句都有手写内容，暂不支持直接合并，请先处理其中一句手写笔记。",
            "code": "handwriting_conflict",
        }

    left_plain = str(keep.get("text") or "").strip()
    right_plain = str(absorb.get("text") or "").strip()
    merged_plain = join_plain_sentences(left_plain, right_plain)
    merged_html = join_html_sentences(
        keep.get("edited_html"),
        absorb.get("edited_html"),
        left_plain=left_plain,
        right_plain=right_plain,
    )
    # If either side had HTML, keep merged HTML; else None (plain only)
    if not keep.get("edited_html") and not absorb.get("edited_html"):
        merged_html = None

    new_start = float(keep.get("start") or 0)
    new_end = float(absorb.get("end") or keep.get("end") or 0)
    if new_end < new_start:
        new_end = new_start

    # Snapshot for undo
    notes_list = load_notes(lesson_id)
    notes_by = {int(n["segment_id"]): n.get("note_html") or "" for n in notes_list}
    zh_list = load_translations_zh(lesson_id)
    zh_by = {int(t["segment_id"]): t.get("text_zh") or "" for t in zh_list}

    layout = load_layout(lesson_id)
    undo = {
        "type": "merge",
        "keep_id": int(keep_id),
        "absorb_id": int(absorb_id),
        "prev_keep": {
            "start": float(keep.get("start") or 0),
            "end": float(keep.get("end") or 0),
            "edited_text": keep.get("edited_text"),
            "edited_html": keep.get("edited_html"),
            "original_text": keep.get("original_text") or keep.get("text"),
            "note_html": notes_by.get(int(keep_id), ""),
            "text_zh": zh_by.get(int(keep_id), ""),
            "handwriting": keep_hand,
            "had_override": str(int(keep_id)) in (layout.get("overrides") or {}),
            "prev_override": (layout.get("overrides") or {}).get(str(int(keep_id))),
        },
        "prev_absorb": {
            "note_html": notes_by.get(int(absorb_id), ""),
            "text_zh": zh_by.get(int(absorb_id), ""),
            "handwriting": abs_hand,
            "edited_text": absorb.get("edited_text"),
            "edited_html": absorb.get("edited_html"),
            "original_text": absorb.get("original_text") or absorb.get("text"),
        },
        "prev_hidden_ids": list(layout.get("hidden_ids") or []),
    }

    # Notes
    merged_notes = join_note_html(notes_by.get(int(keep_id)), notes_by.get(int(absorb_id)))
    save_notes_merge(
        lesson_id,
        [
            {"segment_id": int(keep_id), "note_html": merged_notes},
            {"segment_id": int(absorb_id), "note_html": ""},
        ],
    )

    # Handwriting: keep first, or move second onto first
    if abs_has and not keep_has and abs_hand:
        save_hand_merge(
            lesson_id,
            [
                {
                    "segment_id": int(keep_id),
                    "width": abs_hand.get("width") or 1,
                    "height": abs_hand.get("height") or 1,
                    "strokes": abs_hand.get("strokes") or [],
                },
                {"segment_id": int(absorb_id), "width": 1, "height": 1, "strokes": []},
            ],
        )
    elif abs_has is False and keep_has:
        # clear absorb if any empty page
        save_hand_merge(
            lesson_id,
            [{"segment_id": int(absorb_id), "width": 1, "height": 1, "strokes": []}],
        )
    else:
        # neither, or only keep — still clear absorb page if present
        if abs_hand:
            save_hand_merge(
                lesson_id,
                [{"segment_id": int(absorb_id), "width": 1, "height": 1, "strokes": []}],
            )

    # Chinese: clear both (merged EN needs re-translate)
    merge_translations_zh(
        lesson_id,
        [
            {"segment_id": int(keep_id), "text_zh": ""},
            {"segment_id": int(absorb_id), "text_zh": ""},
        ],
    )

    # Transcript edit on keep = merged text (always store so display is merged)
    original_keep = str(keep.get("original_text") or keep.get("text") or "")
    upsert_edit(
        lesson_id,
        int(keep_id),
        merged_plain,
        original_keep,
        edited_html=merged_html,
    )

    # Layout: hide absorb, override timing on keep
    hidden = set(int(x) for x in (layout.get("hidden_ids") or []))
    hidden.add(int(absorb_id))
    overrides = dict(layout.get("overrides") or {})
    overrides[str(int(keep_id))] = {
        "start": round(new_start, 3),
        "end": round(new_end, 3),
    }
    layout["hidden_ids"] = sorted(hidden)
    layout["overrides"] = overrides
    layout["undo"] = undo
    save_layout(lesson_id, layout)

    return {
        "ok": True,
        "keep_id": int(keep_id),
        "absorb_id": int(absorb_id),
        "text": merged_plain,
        "edited_html": merged_html,
        "start": round(new_start, 3),
        "end": round(new_end, 3),
        "zh_cleared": True,
        "can_undo_merge": True,
    }


def undo_last_merge(
    lesson_id: str,
    *,
    load_notes,
    save_notes_merge,
    load_hand,
    save_hand_merge,
    upsert_edit,
) -> dict:
    if not load_lesson(lesson_id):
        return {"ok": False, "error": "Lesson not found", "code": "not_found"}

    layout = load_layout(lesson_id)
    undo = layout.get("undo")
    if not isinstance(undo, dict) or undo.get("type") != "merge":
        return {"ok": False, "error": "没有可撤销的合并", "code": "no_undo"}

    keep_id = int(undo["keep_id"])
    absorb_id = int(undo["absorb_id"])
    prev_keep = undo.get("prev_keep") or {}
    prev_absorb = undo.get("prev_absorb") or {}

    # Restore layout hidden/overrides
    layout["hidden_ids"] = [int(x) for x in (undo.get("prev_hidden_ids") or [])]
    overrides = dict(layout.get("overrides") or {})
    if prev_keep.get("had_override") and isinstance(prev_keep.get("prev_override"), dict):
        overrides[str(keep_id)] = prev_keep["prev_override"]
    else:
        overrides.pop(str(keep_id), None)
    layout["overrides"] = overrides
    layout["undo"] = None
    save_layout(lesson_id, layout)

    # Restore transcript edits
    orig_keep = str(prev_keep.get("original_text") or "")
    edited_keep = prev_keep.get("edited_text")
    if edited_keep:
        upsert_edit(
            lesson_id,
            keep_id,
            str(edited_keep),
            orig_keep,
            edited_html=prev_keep.get("edited_html"),
        )
    else:
        upsert_edit(lesson_id, keep_id, None, orig_keep)

    orig_abs = str(prev_absorb.get("original_text") or "")
    edited_abs = prev_absorb.get("edited_text")
    if edited_abs:
        upsert_edit(
            lesson_id,
            absorb_id,
            str(edited_abs),
            orig_abs,
            edited_html=prev_absorb.get("edited_html"),
        )
    else:
        upsert_edit(lesson_id, absorb_id, None, orig_abs)

    # Notes
    save_notes_merge(
        lesson_id,
        [
            {"segment_id": keep_id, "note_html": prev_keep.get("note_html") or ""},
            {"segment_id": absorb_id, "note_html": prev_absorb.get("note_html") or ""},
        ],
    )

    # ZH
    merge_translations_zh(
        lesson_id,
        [
            {"segment_id": keep_id, "text_zh": prev_keep.get("text_zh") or ""},
            {"segment_id": absorb_id, "text_zh": prev_absorb.get("text_zh") or ""},
        ],
    )

    # Handwriting
    hand_updates = []
    for sid, snap in ((keep_id, prev_keep.get("handwriting")), (absorb_id, prev_absorb.get("handwriting"))):
        if snap and isinstance(snap, dict) and (snap.get("strokes") or []):
            hand_updates.append(
                {
                    "segment_id": sid,
                    "width": snap.get("width") or 1,
                    "height": snap.get("height") or 1,
                    "strokes": snap.get("strokes") or [],
                }
            )
        else:
            hand_updates.append({"segment_id": sid, "width": 1, "height": 1, "strokes": []})
    if hand_updates:
        save_hand_merge(lesson_id, hand_updates)

    return {
        "ok": True,
        "keep_id": keep_id,
        "absorb_id": absorb_id,
        "can_undo_merge": False,
    }


def segments_to_srt_text(segments: list[dict]) -> str:
    """Build SRT text from active segments (sequential cue numbers for export)."""

    def _fmt(t: float) -> str:
        if t < 0:
            t = 0.0
        ms = int(round(t * 1000))
        h, rem = divmod(ms, 3600_000)
        m, rem = divmod(rem, 60_000)
        s, milli = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"

    blocks: list[str] = []
    for i, seg in enumerate(segments, start=1):
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        start = float(seg.get("start") or 0)
        end = float(seg.get("end") or start)
        blocks.append(f"{i}\n{_fmt(start)} --> {_fmt(end)}\n{text}\n")
    return "\n".join(blocks) + ("\n" if blocks else "")


def segments_to_txt(segments: list[dict]) -> str:
    lines = []
    for seg in segments:
        text = str(seg.get("text") or "").strip()
        if text:
            lines.append(text)
    return "\n".join(lines) + ("\n" if lines else "")


def regenerate_text_exports(lesson_id: str, segments: list[dict], meta: dict | None = None) -> None:
    """Refresh transcript.txt / transcript.json from active (merged) segments."""
    meta = meta or load_lesson(lesson_id) or {}
    dest = lesson_dir(lesson_id)
    title = meta.get("english_title") or meta.get("title") or lesson_id
    lang = meta.get("language") or "en"
    duration = meta.get("duration_sec")
    if duration is None and segments:
        duration = float(segments[-1].get("end") or 0)

    txt_body = segments_to_txt(segments)
    (dest / "transcript.txt").write_text(txt_body, encoding="utf-8")
    payload = {
        "title": title,
        "language": lang,
        "duration": round(float(duration), 3) if duration is not None else None,
        "segments": [
            {"start": seg["start"], "end": seg["end"], "text": seg.get("text") or ""}
            for seg in segments
        ],
    }
    (dest / "transcript.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    # Language-tagged txt companion (keep SRT source file intact for layout base)
    (dest / f"transcript.{lang}.txt").write_text(txt_body, encoding="utf-8")
    # Exportable merged SRT sidecar (does not replace subtitle.srt)
    merged_srt = segments_to_srt_text(segments)
    (dest / "subtitle.merged.srt").write_text(merged_srt, encoding="utf-8")
    (dest / f"subtitle.{lang}.merged.srt").write_text(merged_srt, encoding="utf-8")
