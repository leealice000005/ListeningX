"""精听精练 — collect practiced sentences into numbered review packs."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .lessons import ROOT, load_lesson

DRILLS_DIR = ROOT / "data" / "drills"
INDEX_PATH = DRILLS_DIR / "index.json"

_TITLE_NUM_RE = re.compile(r"精听精练\s*0*(\d+)\s*$")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _ensure_dir() -> None:
    DRILLS_DIR.mkdir(parents=True, exist_ok=True)


def _read_index() -> dict:
    _ensure_dir()
    if not INDEX_PATH.is_file():
        store = {"packs": []}
        _write_index(store)
        return store
    try:
        data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {"packs": []}
        _write_index(data)
        return data
    if not isinstance(data, dict) or not isinstance(data.get("packs"), list):
        data = {"packs": []}
        _write_index(data)
    return data


def _write_index(store: dict) -> None:
    _ensure_dir()
    INDEX_PATH.write_text(
        json.dumps(store, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _pack_path(pack_id: str) -> Path:
    return DRILLS_DIR / f"{pack_id}.json"


def _next_title(existing: list[dict]) -> str:
    max_n = 0
    for p in existing:
        name = str(p.get("title") or "")
        m = _TITLE_NUM_RE.search(name)
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f"精听精练 {max_n + 1:03d}"


def _load_pack(pack_id: str) -> dict | None:
    path = _pack_path(pack_id)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def _save_pack(pack: dict) -> None:
    pack_id = pack["id"]
    path = _pack_path(pack_id)
    path.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    store = _read_index()
    packs = [p for p in store["packs"] if p.get("id") != pack_id]
    packs.append(
        {
            "id": pack_id,
            "title": pack.get("title") or pack_id,
            "item_count": len(pack.get("items") or []),
            "category_id": pack.get("category_id") or None,
            "created_at": pack.get("created_at"),
            "updated_at": pack.get("updated_at"),
        }
    )
    packs.sort(key=lambda p: str(p.get("created_at") or ""), reverse=False)
    store["packs"] = packs
    _write_index(store)


def list_drills(*, category_id: str | None = None) -> list[dict]:
    store = _read_index()
    out = []
    want = (category_id or "").strip() or None
    for meta in store.get("packs") or []:
        if not isinstance(meta, dict) or not meta.get("id"):
            continue
        pack = _load_pack(str(meta["id"]))
        if not pack:
            continue
        cid = (pack.get("category_id") or "").strip() or None
        if want is not None and cid != want:
            continue
        items = pack.get("items") if isinstance(pack.get("items"), list) else []
        sources = []
        seen = set()
        for it in items:
            if not isinstance(it, dict):
                continue
            lid = str(it.get("lesson_id") or "")
            if lid and lid not in seen:
                seen.add(lid)
                sources.append(str(it.get("source_title") or lid))
        out.append(
            {
                "id": pack["id"],
                "title": pack.get("title") or pack["id"],
                "item_count": len(items),
                "category_id": cid,
                "sources": sources[:4],
                "created_at": pack.get("created_at"),
                "updated_at": pack.get("updated_at"),
            }
        )
    out.sort(key=lambda p: str(p.get("created_at") or ""))
    return out


def get_drill(pack_id: str) -> dict | None:
    return _load_pack(pack_id)


def create_drill(*, title: str | None = None, category_id: str | None = None) -> dict:
    store = _read_index()
    existing = store.get("packs") or []
    name = (title or "").strip() or _next_title(existing)
    pack_id = f"drill-{uuid.uuid4().hex[:10]}"
    now = utc_now_iso()
    pack = {
        "id": pack_id,
        "title": name,
        "created_at": now,
        "updated_at": now,
        "items": [],
    }
    cid = (category_id or "").strip()
    if cid:
        pack["category_id"] = cid
    _save_pack(pack)
    return pack


def update_drill(
    pack_id: str,
    *,
    title: str | None = None,
    category_id: str | None = None,
    clear_category: bool = False,
) -> dict:
    pack = _load_pack(pack_id)
    if not pack:
        raise FileNotFoundError("Drill pack not found")
    if title is not None:
        name = str(title).strip()
        if name:
            pack["title"] = name
    if clear_category:
        pack.pop("category_id", None)
    elif category_id is not None:
        cid = str(category_id).strip()
        if cid:
            pack["category_id"] = cid
        else:
            pack.pop("category_id", None)
    pack["updated_at"] = utc_now_iso()
    _save_pack(pack)
    return pack


def delete_drill(pack_id: str) -> bool:
    path = _pack_path(pack_id)
    if path.is_file():
        try:
            path.unlink()
        except OSError:
            return False
    store = _read_index()
    store["packs"] = [p for p in (store.get("packs") or []) if p.get("id") != pack_id]
    _write_index(store)
    return True


def add_items_from_lesson(
    pack_id: str,
    lesson_id: str,
    segment_ids: list[int],
    *,
    load_active_segments,
) -> dict:
    pack = _load_pack(pack_id)
    if not pack:
        raise FileNotFoundError("Drill pack not found")
    meta = load_lesson(lesson_id)
    if not meta:
        raise FileNotFoundError("Lesson not found")
    # Inherit date/category folder from source lesson when pack has none yet.
    if not (pack.get("category_id") or "").strip():
        lid_cat = (meta.get("category_id") or "").strip()
        if lid_cat:
            pack["category_id"] = lid_cat
    segs = load_active_segments(lesson_id)
    by_id = {int(s["id"]): s for s in segs if s.get("id") is not None}
    source_title = (
        (meta.get("english_title") or meta.get("title") or lesson_id).strip() or lesson_id
    )
    items = list(pack.get("items") or [])
    existing_keys = {
        (str(it.get("lesson_id")), int(it.get("segment_id")))
        for it in items
        if isinstance(it, dict) and it.get("segment_id") is not None
    }
    added = 0
    for raw_id in segment_ids:
        sid = int(raw_id)
        seg = by_id.get(sid)
        if not seg:
            continue
        key = (lesson_id, sid)
        if key in existing_keys:
            continue
        display = seg.get("display_index")
        try:
            display_n = int(display) if display is not None else None
        except (TypeError, ValueError):
            display_n = None
        items.append(
            {
                "item_id": uuid.uuid4().hex[:12],
                "lesson_id": lesson_id,
                "segment_id": sid,
                "source_title": source_title,
                "source_display": display_n,
                "text": str(seg.get("text") or ""),
                "start": float(seg.get("start") or 0),
                "end": float(seg.get("end") or 0),
                "added_at": utc_now_iso(),
            }
        )
        existing_keys.add(key)
        added += 1
    pack["items"] = items
    pack["updated_at"] = utc_now_iso()
    _save_pack(pack)
    return {"pack": pack, "added": added}


def build_drill_session(pack_id: str, *, load_active_segments) -> dict:
    """Resolve pack items into playable segments for the trainer UI."""
    pack = _load_pack(pack_id)
    if not pack:
        raise FileNotFoundError("Drill pack not found")
    items = pack.get("items") if isinstance(pack.get("items"), list) else []
    segments: list[dict] = []
    primary_lesson_id = None
    primary_media_kind = "audio"

    for i, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        lesson_id = str(it.get("lesson_id") or "")
        if not lesson_id:
            continue
        meta = load_lesson(lesson_id)
        if not meta:
            continue
        if primary_lesson_id is None:
            primary_lesson_id = lesson_id
            primary_media_kind = "audio" if meta.get("media_kind") == "audio" else "video"

        sid = int(it.get("segment_id"))
        live = None
        try:
            for seg in load_active_segments(lesson_id):
                if int(seg.get("id")) == sid:
                    live = seg
                    break
        except Exception:  # noqa: BLE001
            live = None

        if live:
            text = str(live.get("text") or it.get("text") or "")
            start = float(live.get("start") or it.get("start") or 0)
            end = float(live.get("end") or it.get("end") or 0)
            edited_html = live.get("edited_html")
            edited_text = live.get("edited_text")
            original_text = live.get("original_text") or live.get("text")
            is_edited = bool(live.get("is_edited"))
            words = live.get("words") if isinstance(live.get("words"), list) else []
            word_timing_source = live.get("word_timing_source") or "none"
            source_display = live.get("display_index")
        else:
            text = str(it.get("text") or "")
            start = float(it.get("start") or 0)
            end = float(it.get("end") or 0)
            edited_html = None
            edited_text = None
            original_text = text
            is_edited = False
            words = []
            word_timing_source = "estimated"
            source_display = it.get("source_display")

        try:
            source_display_n = int(source_display) if source_display is not None else None
        except (TypeError, ValueError):
            source_display_n = None

        source_title = str(it.get("source_title") or meta.get("title") or lesson_id)
        segments.append(
            {
                "id": i + 1,
                "display_index": i + 1,
                "lesson_id": lesson_id,
                "source_segment_id": sid,
                "source_title": source_title,
                "source_display": source_display_n,
                "source_label": (
                    f"{source_title} · 第 {source_display_n} 句"
                    if source_display_n
                    else f"{source_title} · seg {sid}"
                ),
                "start": start,
                "end": end,
                "text": text,
                "original_text": original_text,
                "edited_text": edited_text,
                "edited_html": edited_html,
                "is_edited": is_edited,
                "words": words,
                "word_timing_source": word_timing_source,
                "media_kind": "audio" if meta.get("media_kind") == "audio" else "video",
                "item_id": it.get("item_id"),
            }
        )

    return {
        "drill": {
            "id": pack["id"],
            "title": pack.get("title") or pack["id"],
            "item_count": len(segments),
            "created_at": pack.get("created_at"),
            "updated_at": pack.get("updated_at"),
        },
        "segments": segments,
        "primary_lesson_id": primary_lesson_id,
        "primary_media_kind": primary_media_kind,
    }


def _slug_title(title: str, fallback: str) -> str:
    raw = (title or "").strip() or fallback
    slug = re.sub(r"[^\w\-]+", "_", raw, flags=re.UNICODE)[:60]
    return slug or fallback


def export_drill(
    pack_id: str,
    fmt: str,
    *,
    load_active_segments,
) -> tuple[bytes, str, str]:
    """Export only selected drill sentences (not full source lessons).

    Returns (body_bytes, content_type, download_filename).
    """
    from .segment_merge import segments_to_srt_text, segments_to_txt

    session = build_drill_session(pack_id, load_active_segments=load_active_segments)
    segments = session.get("segments") or []
    title = (session.get("drill") or {}).get("title") or pack_id
    slug = _slug_title(title, pack_id)
    fmt = (fmt or "").strip().lower()

    if fmt == "txt":
        body = segments_to_txt(segments).encode("utf-8")
        return body, "text/plain; charset=utf-8", f"{slug}.txt"

    if fmt == "srt":
        body = segments_to_srt_text(segments).encode("utf-8")
        return body, "application/x-subrip; charset=utf-8", f"{slug}.srt"

    if fmt == "json":
        payload = {
            "title": title,
            "id": pack_id,
            "item_count": len(segments),
            "segments": [
                {
                    "id": seg.get("id"),
                    "text": seg.get("text"),
                    "start": seg.get("start"),
                    "end": seg.get("end"),
                    "source_title": seg.get("source_title"),
                    "source_display": seg.get("source_display"),
                    "lesson_id": seg.get("lesson_id"),
                }
                for seg in segments
            ],
        }
        body = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        return body, "application/json; charset=utf-8", f"{slug}.json"

    if fmt == "docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise ImportError(
                "python-docx is required for Word export. "
                "Install with: pip install python-docx"
            ) from exc
        doc = Document()
        doc.add_heading(title, level=1)
        for seg in segments:
            text = str(seg.get("text") or "").strip()
            if not text:
                continue
            label = seg.get("source_label")
            if label:
                p = doc.add_paragraph()
                run = p.add_run(str(label))
                run.italic = True
            doc.add_paragraph(text)
        from io import BytesIO

        buf = BytesIO()
        doc.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"{slug}.docx",
        )

    raise ValueError(f"Unsupported export format: {fmt}")
