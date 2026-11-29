#!/usr/bin/env python3
"""BBC Listening A-B Trainer — local multi-lesson server (stdlib only)."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse
from urllib.request import Request, urlopen

from .categories import (
    UNCATEGORIZED_ID,
    create_category,
    delete_category,
    ensure_categories,
    get_category,
    list_categories,
    rename_category,
)
from .docx_export import export_lesson_docx
from .drills import (
    add_items_from_lesson,
    build_drill_session,
    create_drill,
    delete_drill,
    export_drill,
    get_drill,
    list_drills,
    update_drill,
)
from .lessons import (
    LESSONS_DIR,
    create_lesson_from_files,
    delete_lesson,
    display_title,
    ensure_default_thailand_lesson,
    ensure_transcript_exports,
    lesson_dir,
    list_lessons,
    load_lesson,
    move_lessons_to_category,
    save_lesson,
    stems_match,
    title_from_filename,
    update_lesson,
)
from .multipart_util import parse_multipart
from .word_timing import attach_words_to_segments, load_words_file
from .translations_zh import (
    generate_translations_zh_for_lesson,
    load_translations_zh,
    local_zh_status,
    merge_translations_zh,
    translate_one_segment,
)
from .segment_merge import (
    apply_segment_layout,
    can_undo_merge,
    merge_with_next,
    regenerate_text_exports,
    segments_to_srt_text,
    segments_to_txt,
    undo_last_merge,
)
from .local_zh_subs import apply_local_zh_for_lesson
from .url_import import (
    cancel_job,
    get_job,
    pick_local_video,
    stage_uploaded_video,
    start_local_import,
    start_url_import,
    tool_status,
)
from .reading_import import (
    cancel_reading_import,
    pick_reading_file,
    reading_tool_status,
    stage_uploaded_reading,
    start_reading_import,
)

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"

_TIME_RE = re.compile(
    r"(?P<h>\d{1,2}):(?P<m>\d{2}):(?P<s>\d{2})[,.](?P<ms>\d{1,3})"
)
_TS_LINE = re.compile(
    r"(?P<a>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(?P<b>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})"
)
_TAG_RE = re.compile(r"<[^>]+>")


def parse_ts(value: str) -> float:
    value = value.strip().replace(",", ".")
    m = _TIME_RE.fullmatch(value)
    if not m:
        raise ValueError(f"Bad timestamp: {value!r}")
    h, mi, s = int(m["h"]), int(m["m"]), int(m["s"])
    ms = int(m["ms"].ljust(3, "0")[:3])
    return h * 3600 + mi * 60 + s + ms / 1000.0


def parse_srt(path: Path) -> list[dict]:
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    raw = data.decode("utf-8", errors="replace")
    blocks = re.split(r"\n\s*\n", raw.strip())
    segments: list[dict] = []
    for block in blocks:
        lines = [ln.strip("\ufeff") for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        i = 1 if lines[0].isdigit() else 0
        if i >= len(lines):
            continue
        m = _TS_LINE.search(lines[i])
        if not m:
            continue
        start = parse_ts(m.group("a"))
        end = parse_ts(m.group("b"))
        text = _TAG_RE.sub("", " ".join(lines[i + 1 :]))
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        segments.append(
            {
                "id": len(segments) + 1,
                "start": round(start, 3),
                "end": round(end, 3),
                "text": text,
            }
        )
    return segments


def load_segment_notes(lesson_id: str) -> list[dict]:
    """Return notes as [{segment_id, note_html}, ...], keyed by segment_id."""
    path = lesson_dir(lesson_id) / "notes.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    raw = data.get("notes", data if isinstance(data, list) else [])
    out: list[dict] = []
    seen: set[int] = set()
    if isinstance(raw, dict):
        # allow {"8": "<p>..."} map form
        items = [{"segment_id": k, "note_html": v} for k, v in raw.items()]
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
        html = item.get("note_html", "")
        if not isinstance(html, str):
            continue
        if sid in seen:
            continue
        seen.add(sid)
        out.append({"segment_id": sid, "note_html": html})
    return out


def save_segment_notes(lesson_id: str, notes: list[dict]) -> None:
    path = lesson_dir(lesson_id) / "notes.json"
    # Drop empty notes to keep file small
    cleaned = []
    for item in notes:
        html = (item.get("note_html") or "").strip()
        text = re.sub(r"<[^>]+>", "", html)
        text = text.replace("&nbsp;", " ").strip()
        if not text:
            continue
        cleaned.append(
            {"segment_id": int(item["segment_id"]), "note_html": item["note_html"]}
        )
    path.write_text(
        json.dumps({"notes": cleaned}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def merge_segment_notes(lesson_id: str, updates: list[dict]) -> list[dict]:
    by_id: dict[int, str] = {
        int(n["segment_id"]): n["note_html"] for n in load_segment_notes(lesson_id)
    }
    for item in updates:
        try:
            sid = int(item["segment_id"])
        except (KeyError, TypeError, ValueError):
            continue
        html = item.get("note_html", "")
        if not isinstance(html, str):
            continue
        if len(html) > 200_000:
            continue
        by_id[sid] = html
    merged = [{"segment_id": sid, "note_html": html} for sid, html in sorted(by_id.items())]
    save_segment_notes(lesson_id, merged)
    return load_segment_notes(lesson_id)


def load_handwriting(lesson_id: str) -> list[dict]:
    """Return [{segment_id, width, height, strokes}, ...] from handwriting.json."""
    path = lesson_dir(lesson_id) / "handwriting.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    raw = data.get("pages", [])
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    seen: set[int] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            sid = int(item.get("segment_id"))
        except (TypeError, ValueError):
            continue
        if sid in seen:
            continue
        strokes = item.get("strokes")
        if not isinstance(strokes, list):
            strokes = []
        # Drop empty pages
        if not strokes:
            continue
        try:
            width = float(item.get("width") or 1)
            height = float(item.get("height") or 1)
        except (TypeError, ValueError):
            width, height = 1.0, 1.0
        seen.add(sid)
        out.append(
            {
                "segment_id": sid,
                "width": max(1.0, width),
                "height": max(1.0, height),
                "strokes": strokes,
            }
        )
    return out


def save_handwriting(lesson_id: str, pages: list[dict]) -> None:
    path = lesson_dir(lesson_id) / "handwriting.json"
    cleaned: list[dict] = []
    for item in pages:
        try:
            sid = int(item["segment_id"])
        except (KeyError, TypeError, ValueError):
            continue
        strokes = item.get("strokes")
        if not isinstance(strokes, list) or not strokes:
            continue
        # Soft size guard per page
        if len(json.dumps(strokes, ensure_ascii=False)) > 1_500_000:
            continue
        try:
            width = float(item.get("width") or 1)
            height = float(item.get("height") or 1)
        except (TypeError, ValueError):
            width, height = 1.0, 1.0
        cleaned.append(
            {
                "segment_id": sid,
                "width": max(1.0, width),
                "height": max(1.0, height),
                "strokes": strokes,
            }
        )
    cleaned.sort(key=lambda p: p["segment_id"])
    path.write_text(
        json.dumps({"version": 1, "pages": cleaned}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def merge_handwriting(lesson_id: str, updates: list[dict]) -> list[dict]:
    by_id: dict[int, dict] = {
        int(p["segment_id"]): p for p in load_handwriting(lesson_id)
    }
    for item in updates:
        if not isinstance(item, dict):
            continue
        try:
            sid = int(item["segment_id"])
        except (KeyError, TypeError, ValueError):
            continue
        strokes = item.get("strokes")
        if not isinstance(strokes, list):
            continue
        if not strokes:
            by_id.pop(sid, None)
            continue
        try:
            width = float(item.get("width") or 1)
            height = float(item.get("height") or 1)
        except (TypeError, ValueError):
            width, height = 1.0, 1.0
        by_id[sid] = {
            "segment_id": sid,
            "width": max(1.0, width),
            "height": max(1.0, height),
            "strokes": strokes,
        }
    merged = [by_id[k] for k in sorted(by_id.keys())]
    save_handwriting(lesson_id, merged)
    return load_handwriting(lesson_id)


def load_transcript_edits(lesson_id: str) -> dict[int, dict]:
    """Return {segment_id: {original_text, edited_text, edited_html?}} from transcript_edits.json."""
    path = lesson_dir(lesson_id) / "transcript_edits.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    raw = data.get("edits", [])
    if not isinstance(raw, list):
        return {}
    out: dict[int, dict] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            sid = int(item.get("segment_id"))
        except (TypeError, ValueError):
            continue
        edited = item.get("edited_text")
        if not isinstance(edited, str):
            continue
        original = item.get("original_text")
        if not isinstance(original, str):
            original = ""
        entry = {"original_text": original, "edited_text": edited}
        html = item.get("edited_html")
        if isinstance(html, str) and html.strip():
            entry["edited_html"] = html
        out[sid] = entry
    return out


def save_transcript_edits(lesson_id: str, edits: dict[int, dict]) -> None:
    path = lesson_dir(lesson_id) / "transcript_edits.json"
    items = []
    for sid in sorted(edits.keys()):
        entry = edits[sid]
        edited = (entry.get("edited_text") or "").strip()
        if not edited:
            continue
        row = {
            "segment_id": int(sid),
            "original_text": entry.get("original_text") or "",
            "edited_text": edited,
        }
        html = entry.get("edited_html")
        if isinstance(html, str) and html.strip():
            row["edited_html"] = html
        items.append(row)
    path.write_text(
        json.dumps({"edits": items}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def apply_transcript_edits(lesson_id: str, segments: list[dict]) -> list[dict]:
    """Merge SRT segments with saved edits. Does not rewrite the .srt file."""
    edits = load_transcript_edits(lesson_id)
    out: list[dict] = []
    for seg in segments:
        sid = int(seg["id"])
        original = seg.get("text") or ""
        edit = edits.get(sid)
        edited = None
        edited_html = None
        if edit and isinstance(edit.get("edited_text"), str) and edit["edited_text"].strip():
            edited = edit["edited_text"].strip()
            html = edit.get("edited_html")
            if isinstance(html, str) and html.strip():
                edited_html = html
        display = edited if edited is not None else original
        out.append(
            {
                **seg,
                "original_text": original,
                "edited_text": edited,
                "edited_html": edited_html,
                "text": display,
                "is_edited": (edited is not None and edited != original) or bool(edited_html),
            }
        )
    return out


def load_base_segments(lesson_id: str) -> list[dict]:
    """SRT cues + transcript edits (no merge layout)."""
    meta = load_lesson(lesson_id)
    if not meta:
        return []
    srt = lesson_dir(lesson_id) / meta.get("subtitle", "subtitle.srt")
    segs = parse_srt(srt) if srt.is_file() else []
    return apply_transcript_edits(lesson_id, segs)


def load_active_segments(lesson_id: str) -> list[dict]:
    """Final study/export cues: edits + merge layout + display_index + word timings."""
    segs = apply_segment_layout(lesson_id, load_base_segments(lesson_id))
    words_payload = load_words_file(lesson_dir(lesson_id))
    return attach_words_to_segments(segs, words_payload)


def upsert_transcript_edit(
    lesson_id: str,
    segment_id: int,
    edited_text: str | None,
    original_text: str,
    edited_html: str | None = None,
    *,
    force: bool = False,
) -> dict:
    """Save or clear one segment edit. edited_text=None restores original."""
    edits = load_transcript_edits(lesson_id)
    if edited_text is None:
        edits.pop(segment_id, None)
    else:
        text = edited_text.strip()
        if not text:
            edits.pop(segment_id, None)
        elif (not force) and text == original_text.strip() and not (
            isinstance(edited_html, str) and edited_html.strip()
        ):
            edits.pop(segment_id, None)
        else:
            entry = {
                "original_text": original_text,
                "edited_text": text,
            }
            if isinstance(edited_html, str) and edited_html.strip():
                entry["edited_html"] = edited_html
            edits[segment_id] = entry
    save_transcript_edits(lesson_id, edits)
    return edits.get(segment_id) or {}


def _upsert_edit_for_merge(
    lesson_id: str,
    segment_id: int,
    edited_text: str | None,
    original_text: str,
    edited_html: str | None = None,
) -> dict:
    return upsert_transcript_edit(
        lesson_id,
        segment_id,
        edited_text,
        original_text,
        edited_html=edited_html,
        force=True,
    )


def read_json_file(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


# Meaning Flow / Visual jump. One configured URL only — never hop 8769→8771.
DEFAULT_MEANING_FLOW_ROOT = Path.home() / "Meaning Flow"
DEFAULT_MEANING_FLOW_PORT = 8766


def meaning_flow_root() -> Path:
    raw = (os.environ.get("MEANING_FLOW_ROOT") or "").strip()
    return Path(raw).expanduser() if raw else DEFAULT_MEANING_FLOW_ROOT


def meaning_flow_base() -> str:
    raw = (os.environ.get("MEANING_FLOW_URL") or "").strip().rstrip("/")
    if raw:
        return raw
    port = (os.environ.get("MEANING_FLOW_PORT") or "").strip()
    if port.isdigit():
        return f"http://127.0.0.1:{int(port)}"
    return f"http://127.0.0.1:{DEFAULT_MEANING_FLOW_PORT}"


def _meaning_flow_alive(base: str, timeout: float = 0.5) -> bool:
    for path in ("/health", "/api/status"):
        try:
            req = Request(base.rstrip("/") + path, headers={"Accept": "application/json"})
            with urlopen(req, timeout=timeout) as resp:
                if getattr(resp, "status", 200) != 200:
                    continue
                data = json.loads(resp.read().decode("utf-8", errors="replace") or "{}")
            if data.get("ok") is True or data.get("app") == "meaning-flow":
                return True
        except Exception:
            continue
    return False


def ensure_meaning_flow(timeout: float = 8.0) -> tuple[str, bool, str]:
    base = meaning_flow_base()
    if _meaning_flow_alive(base):
        return base, True, "already"
    root = meaning_flow_root()
    if not (root / "meaning_flow").is_dir():
        return base, False, f"Meaning Flow 目录不存在: {root}"
    parsed = urlparse(base)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or DEFAULT_MEANING_FLOW_PORT
    log_path = root / ".meaning_flow_server.log"
    with log_path.open("ab") as log:
        subprocess.Popen(
            [sys.executable, "-m", "meaning_flow", "--host", host, "--port", str(port)],
            cwd=str(root),
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _meaning_flow_alive(base):
            return base, True, "started"
        time.sleep(0.2)
    return base, False, f"Meaning Flow 启动超时: {base}"


def build_visual_url(
    lesson_id: str = "",
    segment_id: str = "",
    through: str = "",
    continuous: str = "1",
    *,
    start: bool = False,
) -> dict:
    if start:
        base, ok, reason = ensure_meaning_flow()
    else:
        base = meaning_flow_base()
        ok = _meaning_flow_alive(base)
        reason = "already" if ok else "down"
    params: list[str] = []
    if lesson_id:
        params.append("lesson=" + quote(lesson_id, safe=""))
    if continuous != "0":
        params.append("continuous=1")
    if segment_id:
        params.append("seg=" + quote(segment_id, safe=""))
    if through:
        params.append("through=" + quote(through, safe=""))
    visual_url = base.rstrip("/") + "/visual"
    if params:
        visual_url += "?" + "&".join(params)
    return {
        "visual_url": visual_url,
        "visual_base": base,
        "visual_path": "/visual",
        "visual_reachable": ok,
        "visual_reason": reason,
    }


class ABTrainerHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/health":
            visual = build_visual_url()
            self._send_json({"status": "ok", "app": "ListeningX", **visual})
            return

        if path in {"/go-visual", "/visual"}:
            q = parse_qs(parsed.query)
            lesson = (q.get("lesson") or [""])[0].strip()
            segment_id = (q.get("segment_id") or q.get("seg") or q.get("from") or [""])[0].strip()
            through = (q.get("through") or [""])[0].strip()
            continuous = (q.get("continuous") or ["1"])[0].strip() or "1"
            visual = build_visual_url(lesson, segment_id, through, continuous, start=True)
            if not visual["visual_reachable"]:
                self._send_html(
                    503,
                    "<!doctype html><meta charset='utf-8'><title>Visual 打不开</title>"
                    "<p>Meaning Flow 没有启动。</p>"
                    f"<p>{visual.get('visual_reason') or ''}</p>"
                    f"<p>base={visual['visual_base']}</p>",
                )
                return
            self.send_response(302)
            self._cors()
            self.send_header("Location", visual["visual_url"])
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return

        if path == "/api/visual-url":
            q = parse_qs(parsed.query)
            lesson = (q.get("lesson") or [""])[0].strip()
            segment_id = (q.get("segment_id") or q.get("seg") or q.get("from") or [""])[0].strip()
            through = (q.get("through") or [""])[0].strip()
            continuous = (q.get("continuous") or ["1"])[0].strip() or "1"
            self._send_json(build_visual_url(lesson, segment_id, through, continuous, start=True))
            return

        if path in {"/", "/index.html"}:
            self._send_file(STATIC / "index.html", "text/html; charset=utf-8")
            return
        if path in {"/board", "/board.html"}:
            self._send_file(STATIC / "board.html", "text/html; charset=utf-8")
            return
        if path.startswith("/static/"):
            rel = path[len("/static/") :]
            target = (STATIC / rel).resolve()
            if not str(target).startswith(str(STATIC.resolve())) or not target.is_file():
                self.send_error(404)
                return
            ctype, _ = mimetypes.guess_type(str(target))
            self._send_file(target, ctype or "application/octet-stream")
            return

        if path == "/api/lessons":
            qs = parse_qs(parsed.query)
            cat = (qs.get("category_id") or [None])[0]
            self._send_json({"lessons": list_lessons(category_id=cat or None)})
            return

        if path == "/api/categories":
            ensure_categories()
            cats = list_categories()
            counts: dict[str, int] = {c["id"]: 0 for c in cats}
            for lesson in list_lessons():
                cid = lesson.get("category_id") or UNCATEGORIZED_ID
                counts[cid] = counts.get(cid, 0) + 1
            for drill in list_drills():
                cid = (drill.get("category_id") or "").strip()
                if cid and cid in counts:
                    counts[cid] = counts.get(cid, 0) + 1
            for c in cats:
                c["workout_count"] = counts.get(c["id"], 0)
            self._send_json({"categories": cats})
            return

        if path == "/api/drills":
            qs = parse_qs(parsed.query)
            cat = (qs.get("category_id") or [None])[0]
            self._send_json({"drills": list_drills(category_id=cat or None)})
            return

        m = re.fullmatch(r"/api/drills/([^/]+)", path)
        if m:
            pack_id = m.group(1)
            try:
                session = build_drill_session(
                    pack_id, load_active_segments=load_active_segments
                )
            except FileNotFoundError:
                self.send_error(404, "Drill not found")
                return
            self._send_json({"ok": True, **session})
            return

        if path == "/api/import-url/tools":
            self._send_json(tool_status())
            return
        if path == "/api/import-reading/tools":
            self._send_json(reading_tool_status())
            return

        m = re.fullmatch(r"/api/import-url/([^/]+)", path)
        if m:
            job = get_job(m.group(1))
            if not job:
                self.send_error(404, "Job not found")
                return
            self._send_json(job)
            return

        m = re.fullmatch(r"/api/import-reading/([^/]+)", path)
        if m:
            job = get_job(m.group(1))
            if not job:
                self.send_error(404, "Job not found")
                return
            self._send_json(job)
            return

        m = re.fullmatch(r"/api/import-local/([^/]+)", path)
        if m:
            job = get_job(m.group(1))
            if not job:
                self.send_error(404, "Job not found")
                return
            self._send_json(job)
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)", path)
        if m:
            lesson_id = m.group(1)
            meta = load_lesson(lesson_id)
            if not meta:
                self.send_error(404, "Lesson not found")
                return
            d = lesson_dir(lesson_id)
            srt = d / meta.get("subtitle", "subtitle.srt")
            segs = parse_srt(srt) if srt.is_file() else []
            self._send_json(
                {
                    **meta,
                    "segment_count": len(segs),
                    "has_reporting_moves": (d / "reporting_moves.json").is_file(),
                    "has_visual_cues": (d / "visual_cues.json").is_file(),
                    "has_flashcards": (d / "flashcards.json").is_file(),
                }
            )
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/segments", path)
        if m:
            lesson_id = m.group(1)
            meta = load_lesson(lesson_id)
            if not meta:
                self.send_error(404)
                return
            segs = load_active_segments(lesson_id)
            self._send_json(
                {
                    "segments": segs,
                    "can_undo_merge": can_undo_merge(lesson_id),
                }
            )
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/reporting_moves", path)
        if m:
            self._send_json(read_json_file(lesson_dir(m.group(1)) / "reporting_moves.json"))
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/visual_cues", path)
        if m:
            data = read_json_file(lesson_dir(m.group(1)) / "visual_cues.json")
            self._send_json(data if data else {"cues": []})
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/flashcards", path)
        if m:
            data = read_json_file(lesson_dir(m.group(1)) / "flashcards.json")
            self._send_json(data if data else {"cards": []})
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/notes", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            self._send_json({"notes": load_segment_notes(lesson_id)})
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/translations", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            status = local_zh_status(lesson_id)
            self._send_json(
                {
                    "translations": load_translations_zh(lesson_id),
                    "available": bool(status.get("available")),
                    "generation_enabled": bool(status.get("generation_enabled")),
                    "source": "ollama-local",
                    "status": status,
                }
            )
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/handwriting", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            self._send_json({"pages": load_handwriting(lesson_id)})
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/video", path)
        if m:
            lesson_id = m.group(1)
            meta = load_lesson(lesson_id)
            if not meta:
                self.send_error(404)
                return
            video = lesson_dir(lesson_id) / meta.get("video", "video.mp4")
            self._send_video(video)
            return

        m = re.fullmatch(r"/api/drills/([^/]+)/export/(srt|txt|json|docx)", path)
        if m:
            pack_id, fmt = m.group(1), m.group(2)
            try:
                data, ctype, download_name = export_drill(
                    pack_id,
                    fmt,
                    load_active_segments=load_active_segments,
                )
            except FileNotFoundError:
                self.send_error(404, "Drill not found")
                return
            except ImportError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
                return
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
                return
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, status=500)
                return
            self._send_bytes_download(data, ctype, download_name)
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/export/(srt|txt|json|docx)", path)
        if m:
            lesson_id, fmt = m.group(1), m.group(2)
            meta = load_lesson(lesson_id)
            if not meta:
                self.send_error(404, "Lesson not found")
                return
            if fmt == "docx":
                try:
                    data, download_name = export_lesson_docx(
                        lesson_id,
                        load_lesson=load_lesson,
                        lesson_dir=lesson_dir,
                        parse_srt=parse_srt,
                        apply_transcript_edits=apply_transcript_edits,
                        load_segment_notes=load_segment_notes,
                        load_active_segments=load_active_segments,
                    )
                except ImportError as exc:
                    self._send_json({"ok": False, "error": str(exc)}, status=500)
                    return
                except Exception as exc:  # noqa: BLE001
                    self._send_json({"ok": False, "error": str(exc)}, status=500)
                    return
                self._send_bytes_download(
                    data,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    download_name,
                )
                return
            # srt / txt / json — always from active (merged) segments
            try:
                active = load_active_segments(lesson_id)
                regenerate_text_exports(lesson_id, active, meta)
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, status=500)
                return
            dest = lesson_dir(lesson_id)
            meta = load_lesson(lesson_id) or meta
            lang = (meta.get("language") or "en").strip().lower()
            slug = re.sub(r"[^\w\-]+", "_", (display_title(meta) or lesson_id).strip())[:60] or lesson_id
            if fmt == "srt":
                # Prefer merged export; fall back to writing live SRT bytes
                path_file = dest / "subtitle.merged.srt"
                if not path_file.is_file():
                    path_file = dest / f"subtitle.{lang}.merged.srt"
                download_name = f"{slug}.srt"
                ctype = "application/x-subrip; charset=utf-8"
                if not path_file.is_file():
                    body = segments_to_srt_text(active).encode("utf-8")
                    self._send_bytes_download(body, ctype, download_name)
                    return
            elif fmt == "txt":
                path_file = dest / "transcript.txt"
                download_name = f"{slug}.transcript.txt"
                ctype = "text/plain; charset=utf-8"
                if not path_file.is_file():
                    body = segments_to_txt(active).encode("utf-8")
                    self._send_bytes_download(body, ctype, download_name)
                    return
            else:
                path_file = dest / "transcript.json"
                download_name = f"{slug}.transcript.json"
                ctype = "application/json; charset=utf-8"
            if not path_file.is_file():
                self.send_error(404, "Export file not found")
                return
            self._send_download(path_file, ctype, download_name)
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/flashcards/images/([^/]+)", path)
        if m:
            lesson_id, name = m.group(1), m.group(2)
            if ".." in name:
                self.send_error(403)
                return
            target = (lesson_dir(lesson_id) / "flashcards" / "images" / name).resolve()
            base = (lesson_dir(lesson_id) / "flashcards" / "images").resolve()
            if not str(target).startswith(str(base)) or not target.is_file():
                self.send_error(404)
                return
            self._send_file(target, "image/jpeg")
            return

        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/api/lessons":
            self._create_lesson_upload()
            return
        if path == "/api/categories":
            self._create_category()
            return
        if path == "/api/drills":
            self._create_or_fill_drill()
            return
        m = re.fullmatch(r"/api/drills/([^/]+)/items", path)
        if m:
            self._add_drill_items(m.group(1))
            return
        if path == "/api/import-url":
            self._start_url_import()
            return
        if path == "/api/import-reading":
            self._start_reading_import()
            return
        if path == "/api/import-local":
            self._start_local_import()
            return
        if path == "/api/pick-local-video":
            self._pick_local_video()
            return
        if path == "/api/pick-reading-file":
            self._pick_reading_file()
            return
        if path == "/api/import-local/upload":
            self._upload_local_video()
            return
        if path == "/api/import-reading/upload":
            self._upload_reading_file()
            return
        m = re.fullmatch(r"/api/import-url/([^/]+)/cancel", path)
        if m:
            job = cancel_job(m.group(1))
            if not job:
                self._send_json({"ok": False, "error": "Job not found"}, status=404)
                return
            self._send_json({"ok": True, "job": job})
            return
        m = re.fullmatch(r"/api/import-reading/([^/]+)/cancel", path)
        if m:
            try:
                job = cancel_reading_import(m.group(1))
            except FileNotFoundError:
                self._send_json({"ok": False, "error": "Job not found"}, status=404)
                return
            self._send_json({"ok": True, "job": job})
            return
        m = re.fullmatch(r"/api/import-local/([^/]+)/cancel", path)
        if m:
            job = cancel_job(m.group(1))
            if not job:
                self._send_json({"ok": False, "error": "Job not found"}, status=404)
                return
            self._send_json({"ok": True, "job": job})
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/segments/merge", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(body.decode("utf-8")) if body else {}
            except json.JSONDecodeError:
                self.send_error(400, "Invalid JSON")
                return
            if not isinstance(payload, dict):
                payload = {}
            try:
                segment_id = int(payload.get("segment_id"))
            except (TypeError, ValueError):
                self._send_json({"ok": False, "error": "Invalid segment_id"}, status=400)
                return
            result = merge_with_next(
                lesson_id,
                segment_id,
                load_notes=load_segment_notes,
                save_notes_merge=merge_segment_notes,
                load_hand=load_handwriting,
                save_hand_merge=merge_handwriting,
                upsert_edit=_upsert_edit_for_merge,
                get_base_segments=load_base_segments,
            )
            if not result.get("ok"):
                code = result.get("code")
                status = 409 if code == "handwriting_conflict" else 400
                if code == "not_found":
                    status = 404
                self._send_json(result, status=status)
                return
            segs = load_active_segments(lesson_id)
            try:
                regenerate_text_exports(lesson_id, segs, load_lesson(lesson_id))
            except Exception as exc:  # noqa: BLE001
                print(f"[MERGE] export refresh failed: {exc}", flush=True)
            result["segments"] = segs
            result["notes"] = load_segment_notes(lesson_id)
            result["translations"] = load_translations_zh(lesson_id)
            result["pages"] = load_handwriting(lesson_id)
            self._send_json(result)
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/segments/merge-undo", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            result = undo_last_merge(
                lesson_id,
                load_notes=load_segment_notes,
                save_notes_merge=merge_segment_notes,
                load_hand=load_handwriting,
                save_hand_merge=merge_handwriting,
                upsert_edit=_upsert_edit_for_merge,
            )
            if not result.get("ok"):
                self._send_json(result, status=400)
                return
            segs = load_active_segments(lesson_id)
            try:
                regenerate_text_exports(lesson_id, segs, load_lesson(lesson_id))
            except Exception as exc:  # noqa: BLE001
                print(f"[MERGE] export refresh failed: {exc}", flush=True)
            result["segments"] = segs
            result["notes"] = load_segment_notes(lesson_id)
            result["translations"] = load_translations_zh(lesson_id)
            result["pages"] = load_handwriting(lesson_id)
            self._send_json(result)
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/translations/translate", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(body.decode("utf-8")) if body else {}
            except json.JSONDecodeError:
                self.send_error(400, "Invalid JSON")
                return
            if not isinstance(payload, dict):
                payload = {}
            try:
                segment_id = int(payload.get("segment_id"))
            except (TypeError, ValueError):
                self.send_error(400, "Invalid segment_id")
                return
            text = payload.get("text")
            if text is not None and not isinstance(text, str):
                self.send_error(400, "Invalid text")
                return
            force = bool(payload.get("force"))
            src = text if isinstance(text, str) else ""
            print(
                f"[ZH translate backend recv] lesson={lesson_id} segment={segment_id} "
                f"force={force} payload_text_length={len(src)}",
                flush=True,
            )
            result = translate_one_segment(
                lesson_id, segment_id, text=text, force=force
            )
            if not result.get("ok"):
                print(
                    f"[TRANSLATE] fail code={result.get('code')} error={result.get('error')}",
                    flush=True,
                )
                status = 503 if result.get("code") in {
                    "unreachable",
                    "model_missing",
                    "timeout",
                    "http_error",
                } else 400
                self._send_json(result, status=status)
                return
            print(
                f"[TRANSLATE] ok cached={result.get('cached')} zh_len={len(result.get('text_zh') or '')}",
                flush=True,
            )
            self._send_json(result, status=200)
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/translations/generate", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            # Batch generate intentionally disabled — single-sentence only.
            result = generate_translations_zh_for_lesson(lesson_id)
            self._send_json(result, status=200)
            return

        self.send_error(404)

    def _create_category(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "Invalid JSON"}, status=400)
            return
        try:
            cat = create_category(str(payload.get("name") or ""))
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self._send_json({"ok": True, "category": cat})

    def _create_or_fill_drill(self) -> None:
        """POST /api/drills — create pack; optional lesson_id + segment_ids to fill."""
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "Invalid JSON"}, status=400)
            return
        title = payload.get("title")
        if title is not None and not isinstance(title, str):
            title = None
        category_id = payload.get("category_id")
        if category_id is not None and not isinstance(category_id, str):
            category_id = None
        pack = create_drill(title=title, category_id=category_id)
        lesson_id = payload.get("lesson_id")
        segment_ids = payload.get("segment_ids")
        added = 0
        if isinstance(lesson_id, str) and lesson_id.strip() and isinstance(segment_ids, list):
            try:
                ids = [int(x) for x in segment_ids]
            except (TypeError, ValueError):
                self._send_json({"ok": False, "error": "Invalid segment_ids"}, status=400)
                return
            try:
                result = add_items_from_lesson(
                    pack["id"],
                    lesson_id.strip(),
                    ids,
                    load_active_segments=load_active_segments,
                )
                pack = result["pack"]
                added = int(result.get("added") or 0)
            except FileNotFoundError as exc:
                delete_drill(pack["id"])
                self._send_json({"ok": False, "error": str(exc)}, status=404)
                return
        self._send_json({"ok": True, "drill": pack, "added": added})

    def _update_drill(self, pack_id: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "Invalid JSON"}, status=400)
            return
        if not isinstance(payload, dict):
            self._send_json({"ok": False, "error": "Invalid payload"}, status=400)
            return
        kwargs: dict = {}
        if "title" in payload:
            kwargs["title"] = payload.get("title")
        if "category_id" in payload:
            cid = payload.get("category_id")
            if cid is None or (isinstance(cid, str) and not cid.strip()):
                kwargs["clear_category"] = True
            elif isinstance(cid, str):
                kwargs["category_id"] = cid.strip()
            else:
                self._send_json({"ok": False, "error": "Invalid category_id"}, status=400)
                return
        if not kwargs:
            self._send_json({"ok": False, "error": "Nothing to update"}, status=400)
            return
        try:
            pack = update_drill(pack_id, **kwargs)
        except FileNotFoundError:
            self._send_json({"ok": False, "error": "Drill not found"}, status=404)
            return
        self._send_json({"ok": True, "drill": pack})

    def _add_drill_items(self, pack_id: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "Invalid JSON"}, status=400)
            return
        lesson_id = payload.get("lesson_id")
        segment_ids = payload.get("segment_ids")
        if not isinstance(lesson_id, str) or not lesson_id.strip():
            self._send_json({"ok": False, "error": "Missing lesson_id"}, status=400)
            return
        if not isinstance(segment_ids, list) or not segment_ids:
            self._send_json({"ok": False, "error": "Missing segment_ids"}, status=400)
            return
        try:
            ids = [int(x) for x in segment_ids]
        except (TypeError, ValueError):
            self._send_json({"ok": False, "error": "Invalid segment_ids"}, status=400)
            return
        try:
            result = add_items_from_lesson(
                pack_id,
                lesson_id.strip(),
                ids,
                load_active_segments=load_active_segments,
            )
        except FileNotFoundError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=404)
            return
        self._send_json({"ok": True, "drill": result["pack"], "added": result.get("added", 0)})

    def _start_url_import(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "Invalid JSON"}, status=400)
            return
        url = payload.get("url")
        title = payload.get("title")
        category_id = payload.get("category_id")
        cookies = payload.get("cookies")
        if title is not None and not isinstance(title, str):
            title = None
        if category_id is not None and not isinstance(category_id, str):
            category_id = None
        if cookies is not None and not isinstance(cookies, str):
            cookies = None
        try:
            job = start_url_import(
                url=str(url or ""),
                title=title,
                category_id=category_id,
                cookies=cookies,
            )
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        except RuntimeError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self._send_json({"ok": True, "job": job})

    def _start_local_import(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "Invalid JSON"}, status=400)
            return
        path = payload.get("path")
        title = payload.get("title")
        category_id = payload.get("category_id")
        language = payload.get("language")
        if title is not None and not isinstance(title, str):
            title = None
        if category_id is not None and not isinstance(category_id, str):
            category_id = None
        if language is not None and not isinstance(language, str):
            language = None
        try:
            job = start_local_import(
                path=str(path or ""),
                title=title,
                category_id=category_id,
                language=language,
            )
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        except (RuntimeError, FileNotFoundError) as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self._send_json({"ok": True, "job": job})

    def _pick_local_video(self) -> None:
        try:
            info = pick_local_video()
        except ValueError as exc:
            # User cancelled Finder
            self._send_json({"ok": False, "cancelled": True, "error": str(exc)}, status=400)
            return
        except RuntimeError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=500)
            return
        except FileNotFoundError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self._send_json({"ok": True, "file": info})

    def _upload_local_video(self) -> None:
        """Stage a dragged/dropped video for local import (one copy into processing/)."""
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            self.send_error(400, "Expected multipart/form-data")
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            self.send_error(400, "Empty body")
            return
        if length > 2 * 1024 * 1024 * 1024:
            self.send_error(413, "File too large")
            return

        tmp_dir = Path(tempfile.mkdtemp(prefix="lrx_local_"))
        try:
            with tempfile.SpooledTemporaryFile(max_size=32 * 1024 * 1024) as spool:
                remaining = length
                while remaining > 0:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        break
                    spool.write(chunk)
                    remaining -= len(chunk)
                spool.seek(0)
                parsed = parse_multipart(spool, ctype, tmp_dir)

            files = parsed["files"]  # type: ignore
            video_info = files.get("video") or files.get("file")
            if not video_info:
                self._send_json({"ok": False, "error": "Need a video or audio file"}, status=400)
                return
            vname = str(video_info["filename"])
            info = stage_uploaded_video(filename=vname, src_path=Path(video_info["path"]))
            self._send_json({"ok": True, "file": info})
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:  # noqa: BLE001
            self._send_json({"ok": False, "error": str(exc)}, status=500)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def _start_reading_import(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "Invalid JSON"}, status=400)
            return
        path = payload.get("path")
        title = payload.get("title")
        category_id = payload.get("category_id")
        voice = payload.get("voice") or "bm_george"
        if title is not None and not isinstance(title, str):
            title = None
        if category_id is not None and not isinstance(category_id, str):
            category_id = None
        if not isinstance(voice, str):
            voice = "bm_george"
        try:
            job = start_reading_import(
                source_path=str(path or ""),
                title=title,
                category_id=category_id,
                voice=voice,
            )
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        except (RuntimeError, FileNotFoundError) as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self._send_json({"ok": True, "job": job})

    def _pick_reading_file(self) -> None:
        try:
            info = pick_reading_file()
        except ValueError as exc:
            self._send_json({"ok": False, "cancelled": True, "error": str(exc)}, status=400)
            return
        except RuntimeError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=500)
            return
        except FileNotFoundError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self._send_json({"ok": True, "file": info})

    def _upload_reading_file(self) -> None:
        """Stage a dragged/dropped reading document for import."""
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            self.send_error(400, "Expected multipart/form-data")
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            self.send_error(400, "Empty body")
            return
        if length > 200 * 1024 * 1024:
            self.send_error(413, "File too large")
            return

        tmp_dir = Path(tempfile.mkdtemp(prefix="lrx_reading_"))
        try:
            with tempfile.SpooledTemporaryFile(max_size=32 * 1024 * 1024) as spool:
                remaining = length
                while remaining > 0:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        break
                    spool.write(chunk)
                    remaining -= len(chunk)
                spool.seek(0)
                parsed = parse_multipart(spool, ctype, tmp_dir)

            files = parsed["files"]  # type: ignore
            doc_info = files.get("document") or files.get("file") or files.get("reading")
            if not doc_info:
                self._send_json({"ok": False, "error": "Need a .pdf / .pages / .txt / .docx file"}, status=400)
                return
            name = str(doc_info["filename"])
            info = stage_uploaded_reading(filename=name, src_path=Path(doc_info["path"]))
            self._send_json({"ok": True, "file": info})
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:  # noqa: BLE001
            self._send_json({"ok": False, "error": str(exc)}, status=500)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        m = re.fullmatch(r"/api/lessons/([^/]+)/transcript-edits", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                self.send_error(400, "Invalid JSON")
                return
            try:
                segment_id = int(payload.get("segment_id"))
            except (TypeError, ValueError):
                self.send_error(400, "Missing segment_id")
                return

            meta = load_lesson(lesson_id)
            srt = lesson_dir(lesson_id) / meta.get("subtitle", "subtitle.srt")
            segs = parse_srt(srt) if srt.is_file() else []
            match = next((s for s in segs if int(s["id"]) == segment_id), None)
            if not match:
                self.send_error(404, "Segment not found")
                return
            original_text = match["text"]

            if payload.get("restore"):
                upsert_transcript_edit(lesson_id, segment_id, None, original_text)
                self._send_json(
                    {
                        "ok": True,
                        "segment_id": segment_id,
                        "original_text": original_text,
                        "edited_text": None,
                        "edited_html": None,
                        "text": original_text,
                        "is_edited": False,
                    }
                )
                return

            edited_text = payload.get("edited_text")
            if not isinstance(edited_text, str):
                self.send_error(400, "Missing edited_text")
                return
            if len(edited_text) > 20_000:
                self.send_error(413, "Text too large")
                return
            edited_html = payload.get("edited_html")
            if edited_html is not None and not isinstance(edited_html, str):
                edited_html = None
            if isinstance(edited_html, str) and len(edited_html) > 60_000:
                self.send_error(413, "HTML too large")
                return

            upsert_transcript_edit(
                lesson_id, segment_id, edited_text, original_text, edited_html=edited_html
            )
            cleaned = edited_text.strip()
            has_html = isinstance(edited_html, str) and bool(edited_html.strip())
            text_changed = bool(cleaned) and cleaned != original_text.strip()
            # Format-only marks (bold/color/underline) still count as an edit.
            is_edited = text_changed or (bool(cleaned) and has_html)
            display = cleaned if cleaned else original_text
            html_out = edited_html if (is_edited and has_html) else None
            self._send_json(
                {
                    "ok": True,
                    "segment_id": segment_id,
                    "original_text": original_text,
                    "edited_text": cleaned if is_edited else None,
                    "edited_html": html_out,
                    "text": display if is_edited else original_text,
                    "is_edited": is_edited,
                }
            )
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/notes", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                self.send_error(400, "Invalid JSON")
                return

            updates: list[dict] = []
            if isinstance(payload.get("notes"), list):
                updates = [n for n in payload["notes"] if isinstance(n, dict)]
            elif "segment_id" in payload:
                updates = [payload]
            else:
                self.send_error(400, "Expected segment_id + note_html, or notes[]")
                return

            if not updates:
                self.send_error(400, "No notes to save")
                return

            total = sum(len(str(u.get("note_html") or "")) for u in updates)
            if total > 2_000_000:
                self.send_error(413, "Notes too large")
                return

            merge_segment_notes(lesson_id, updates)
            self._send_json({"ok": True})
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/translations", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                self.send_error(400, "Invalid JSON")
                return
            updates: list[dict] = []
            if isinstance(payload.get("translations"), list):
                updates = [t for t in payload["translations"] if isinstance(t, dict)]
            elif "segment_id" in payload:
                updates = [payload]
            else:
                self.send_error(400, "Expected segment_id + text_zh, or translations[]")
                return
            if not updates:
                self.send_error(400, "No translations to save")
                return
            merge_translations_zh(lesson_id, updates)
            self._send_json({"ok": True, "translations": load_translations_zh(lesson_id)})
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)/handwriting", path)
        if m:
            lesson_id = m.group(1)
            if not load_lesson(lesson_id):
                self.send_error(404, "Lesson not found")
                return
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                self.send_error(400, "Invalid JSON")
                return
            updates: list[dict] = []
            if isinstance(payload.get("pages"), list):
                updates = [p for p in payload["pages"] if isinstance(p, dict)]
            elif "segment_id" in payload:
                updates = [payload]
            else:
                self.send_error(400, "Expected pages[] or segment_id + strokes")
                return
            if not updates:
                self.send_error(400, "No handwriting pages")
                return
            blob = json.dumps(updates, ensure_ascii=False)
            if len(blob) > 4_000_000:
                self.send_error(413, "Handwriting too large")
                return
            pages = merge_handwriting(lesson_id, updates)
            self._send_json({"ok": True, "pages": pages})
            return

        self.send_error(404)

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        m = re.fullmatch(r"/api/categories/([^/]+)", path)
        if m:
            category_id = m.group(1)
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json({"ok": False, "error": "Invalid JSON"}, status=400)
                return
            try:
                cat = rename_category(category_id, str(payload.get("name") or ""))
            except FileNotFoundError:
                self._send_json({"ok": False, "error": "Category not found"}, status=404)
                return
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
                return
            self._send_json({"ok": True, "category": cat})
            return

        m = re.fullmatch(r"/api/drills/([^/]+)", path)
        if m:
            self._update_drill(m.group(1))
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)", path)
        if not m:
            self.send_error(404)
            return
        lesson_id = m.group(1)
        if not load_lesson(lesson_id):
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return

        kwargs: dict = {}
        if "english_title" in payload:
            kwargs["english_title"] = str(payload.get("english_title") or "")
        if "chinese_title" in payload:
            kwargs["chinese_title"] = str(payload.get("chinese_title") or "")
        if "category_id" in payload:
            cid = str(payload.get("category_id") or "").strip()
            if cid and not get_category(cid):
                self._send_json({"ok": False, "error": "Category not found"}, status=400)
                return
            kwargs["category_id"] = cid or UNCATEGORIZED_ID
        # Backward compat: title → english_title when english_title not sent
        if "title" in payload and "english_title" not in kwargs:
            kwargs["english_title"] = str(payload.get("title") or "").strip()

        if not kwargs:
            self._send_json(load_lesson(lesson_id))
            return
        try:
            meta = update_lesson(lesson_id, **kwargs)
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self._send_json(meta)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        m = re.fullmatch(r"/api/categories/([^/]+)", path)
        if m:
            category_id = m.group(1)
            try:
                moved = move_lessons_to_category(category_id, UNCATEGORIZED_ID)
                result = delete_category(category_id)
            except FileNotFoundError:
                self._send_json({"ok": False, "error": "Category not found"}, status=404)
                return
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
                return
            self._send_json({**result, "moved_workouts": moved})
            return

        m = re.fullmatch(r"/api/drills/([^/]+)", path)
        if m:
            pack_id = m.group(1)
            if not get_drill(pack_id):
                self._send_json({"ok": False, "error": "Drill not found"}, status=404)
                return
            delete_drill(pack_id)
            self._send_json({"ok": True, "deleted_id": pack_id})
            return

        m = re.fullmatch(r"/api/lessons/([^/]+)", path)
        if m:
            lesson_id = m.group(1)
            try:
                delete_lesson(lesson_id)
            except FileNotFoundError:
                self._send_json({"ok": False, "error": "Lesson not found"}, status=404)
                return
            self._send_json({"ok": True, "deleted_id": lesson_id})
            return

        self.send_error(404)

    def _create_lesson_upload(self) -> None:
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            self.send_error(400, "Expected multipart/form-data")
            return

        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            self.send_error(400, "Empty body")
            return
        # Cap ~2GB personal local use
        if length > 2 * 1024 * 1024 * 1024:
            self.send_error(413, "File too large")
            return

        tmp_dir = Path(tempfile.mkdtemp(prefix="bbc_upload_"))
        try:
            with tempfile.SpooledTemporaryFile(max_size=32 * 1024 * 1024) as spool:
                remaining = length
                while remaining > 0:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        break
                    spool.write(chunk)
                    remaining -= len(chunk)
                spool.seek(0)
                parsed = parse_multipart(spool, ctype, tmp_dir)

            fields = parsed["fields"]  # type: ignore
            files = parsed["files"]  # type: ignore
            title = str(fields.get("title") or "").strip() or None
            category_id = str(fields.get("category_id") or "").strip() or None
            force = str(fields.get("force") or "").lower() in {"1", "true", "yes"}

            video_info = files.get("video") or files.get("mp4")
            srt_info = files.get("srt") or files.get("subtitle") or files.get("srt_en")
            srt_zh_info = files.get("srt_zh") or files.get("subtitle_zh") or files.get("zh_srt")
            if not video_info or not srt_info:
                self._send_json(
                    {"ok": False, "error": "Need both video (.mp4) and English subtitle (.srt)"},
                    status=400,
                )
                return

            vname = str(video_info["filename"])
            sname = str(srt_info["filename"])
            if not vname.lower().endswith(".mp4"):
                self._send_json({"ok": False, "error": "Video must be .mp4"}, status=400)
                return
            if not sname.lower().endswith(".srt"):
                self._send_json({"ok": False, "error": "English subtitle must be .srt"}, status=400)
                return
            if srt_zh_info:
                zh_name = str(srt_zh_info["filename"])
                if not zh_name.lower().endswith(".srt"):
                    self._send_json({"ok": False, "error": "Chinese subtitle must be .srt"}, status=400)
                    return

            matched = stems_match(vname, sname)
            if not matched and not force:
                self._send_json(
                    {
                        "ok": False,
                        "needs_confirm": True,
                        "message": "MP4 and SRT filenames look different. Confirm they belong together?",
                        "video_name": vname,
                        "srt_name": sname,
                        "suggested_title": title or title_from_filename(vname),
                    },
                    status=409,
                )
                return

            meta = create_lesson_from_files(
                video_src=Path(video_info["path"]),
                srt_src=Path(srt_info["path"]),
                title=title or title_from_filename(vname),
                category_id=category_id,
                copy_video=True,
            )
            # Local Chinese only — never call cloud translation APIs.
            zh_path = Path(srt_zh_info["path"]) if srt_zh_info else None
            zh_info = apply_local_zh_for_lesson(meta["lesson_id"], srt_zh_path=zh_path)
            meta["local_zh"] = zh_info
            self._send_json({"ok": True, "lesson": meta, "local_zh": zh_info})
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, status=500)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def _send_json(self, obj: object, status: int = 200) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_html(self, status: int, html: str) -> None:
        data = html.encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, path: Path, content_type: str) -> None:
        data = path.read_bytes()
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_download(self, path: Path, content_type: str, filename: str) -> None:
        self._send_bytes_download(path.read_bytes(), content_type, filename)

    def _send_bytes_download(self, data: bytes, content_type: str, filename: str) -> None:
        # BaseHTTPRequestHandler encodes headers as latin-1. Non-ASCII in
        # filename="..." raises UnicodeEncodeError and aborts the response
        # (browser shows a network error). Keep quoted filename ASCII-only;
        # put the real Unicode name only in filename* (RFC 5987).
        safe_ascii = re.sub(r"[^A-Za-z0-9._\-]+", "_", filename).strip("._") or "download"
        starred = quote(filename, safe="")
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header(
            "Content-Disposition",
            f"attachment; filename=\"{safe_ascii}\"; filename*=UTF-8''{starred}",
        )
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_video(self, path: Path) -> None:
        if not path.is_file():
            self.send_error(404, "Video not found")
            return

        file_size = path.stat().st_size
        range_header = self.headers.get("Range")
        ext = path.suffix.lower()
        ctype = {
            ".mp4": "video/mp4",
            ".webm": "video/webm",
            ".mp3": "audio/mpeg",
            ".m4a": "audio/mp4",
            ".wav": "audio/wav",
            ".ogg": "audio/ogg",
            ".aac": "audio/aac",
            ".flac": "audio/flac",
        }.get(ext, "application/octet-stream")

        if range_header:
            m = re.match(r"bytes=(\d*)-(\d*)", range_header.strip())
            if not m:
                self.send_error(400, "Invalid Range")
                return
            start_s, end_s = m.group(1), m.group(2)
            start = int(start_s) if start_s else 0
            end = int(end_s) if end_s else file_size - 1
            end = min(end, file_size - 1)
            if start > end or start >= file_size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.end_headers()
                return
            length = end - start + 1
            self.send_response(206)
            self._cors()
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(length))
            self.end_headers()
            with path.open("rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(1024 * 256, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            return

        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(file_size))
        self.end_headers()
        with path.open("rb") as f:
            while True:
                chunk = f.read(1024 * 256)
                if not chunk:
                    break
                self.wfile.write(chunk)


def main(argv: list[str] | None = None) -> int:
    from .env_load import load_project_env

    env_path = load_project_env(override=True)

    parser = argparse.ArgumentParser(description="BBC Listening A-B Trainer (local multi-lesson)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    LESSONS_DIR.mkdir(parents=True, exist_ok=True)
    ensure_categories()
    seeded = ensure_default_thailand_lesson()
    lessons = list_lessons()

    server = ThreadingHTTPServer((args.host, args.port), ABTrainerHandler)
    url = f"http://{args.host}:{args.port}/"
    print("BBC Listening A-B Trainer")
    print(f"  python      : {sys.executable}")
    print(f"  lessons dir : {LESSONS_DIR}")
    print(f"  lessons     : {len(lessons)}")
    if seeded:
        print(f"  seeded      : {seeded['lesson_id']}")
    if env_path:
        print(f"  env file    : {env_path}")
    print("  chinese     : local subtitles only (no cloud translation)")
    print(f"  open        : {url}")
    print("Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
