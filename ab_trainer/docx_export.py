"""Build a Listening Ripper X lesson Word (.docx) from saved transcript + notes."""

from __future__ import annotations

import html as html_lib
import io
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


def _ensure_docx_import() -> None:
    """Import python-docx; fall back to project .venv site-packages if needed."""
    try:
        import docx  # noqa: F401

        return
    except ImportError:
        pass
    root = Path(__file__).resolve().parent.parent
    venv_lib = root / ".venv" / "lib"
    if venv_lib.is_dir():
        for site in sorted(venv_lib.glob("python*/site-packages")):
            site_s = str(site)
            if site_s not in sys.path:
                sys.path.insert(0, site_s)
            try:
                import docx  # noqa: F401

                return
            except ImportError:
                continue
    raise ImportError(
        "python-docx is required for Word export. "
        "Install with: python3 -m venv .venv && .venv/bin/pip install python-docx"
    )


# Colors used by the in-app formatting toolbar
_NOTE_RED = (0xB5, 0x4A, 0x3C)
_CUE_BLUE = (0x1F, 0x8F, 0xFF)
_NOTE_HL = (0xFF, 0xF5, 0x9D)


def safe_docx_filename(meta: dict, lesson_id: str) -> str:
    """Build a filesystem-safe .docx name from lesson titles."""
    en = (meta.get("english_title") or "").strip()
    zh = (meta.get("chinese_title") or "").strip()
    title = (meta.get("title") or "").strip()
    if en and zh:
        base = f"{en}_{zh}"
    elif en:
        base = en
    elif zh:
        base = zh
    else:
        base = title or lesson_id or "lesson"
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", base)
    base = re.sub(r"\s+", "_", base)
    base = re.sub(r"_+", "_", base).strip("._")
    if not base:
        base = lesson_id or "lesson"
    return f"{base[:100]}.docx"


def _parse_css_color(value: str) -> tuple[int, int, int] | None:
    value = (value or "").strip().lower()
    if not value:
        return None
    m = re.match(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", value)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))
    m = re.match(r"#([0-9a-f]{6})$", value)
    if m:
        h = m.group(1)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    m = re.match(r"#([0-9a-f]{3})$", value)
    if m:
        h = m.group(1)
        return int(h[0] * 2, 16), int(h[1] * 2, 16), int(h[2] * 2, 16)
    return None


def _parse_style(style: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for part in (style or "").split(";"):
        if ":" not in part:
            continue
        key, val = part.split(":", 1)
        key = key.strip().lower()
        val = val.strip()
        if key in ("color", "background-color", "background"):
            color = _parse_css_color(val)
            if color:
                out[key if key != "background" else "background-color"] = color
        elif key == "font-weight":
            if val.isdigit():
                out["bold"] = int(val) >= 600
            elif val in ("bold", "bolder"):
                out["bold"] = True
        elif key == "text-decoration" or key == "text-decoration-line":
            if "underline" in val:
                out["underline"] = True
    return out


def _is_red(rgb: tuple[int, int, int] | None) -> bool:
    if not rgb:
        return False
    r, g, b = rgb
    # Match toolbar red and nearby reds from contenteditable
    return r >= 150 and g <= 100 and b <= 100 and r > g + 30 and r > b + 30


def _is_blue(rgb: tuple[int, int, int] | None) -> bool:
    if not rgb:
        return False
    r, g, b = rgb
    # Bright / slate blues used by Transcript marks (not near-black, not purple)
    return b >= 140 and b > r + 40 and b >= g and r <= 140


def _is_highlight(rgb: tuple[int, int, int] | None) -> bool:
    if not rgb:
        return False
    r, g, b = rgb
    return r >= 230 and g >= 220 and b <= 200


class _RichRun:
    __slots__ = ("text", "bold", "red", "blue", "underline", "highlight")

    def __init__(
        self,
        text: str,
        bold: bool = False,
        red: bool = False,
        blue: bool = False,
        underline: bool = False,
        highlight: bool = False,
    ):
        self.text = text
        self.bold = bold
        self.red = red
        self.blue = blue
        self.underline = underline
        self.highlight = highlight


class _HtmlToRuns(HTMLParser):
    """Convert a small contenteditable HTML fragment into paragraphs of runs."""

    BLOCK_TAGS = {"div", "p", "li", "tr", "h1", "h2", "h3", "h4", "br"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.paragraphs: list[list[_RichRun]] = [[]]
        self._bold = 0
        self._red = 0
        self._blue = 0
        self._underline = 0
        self._hl = 0
        self._style_stack: list[dict[str, Any]] = []
        self._push_flags: list[bool] = []

    def _flags(self) -> tuple[bool, bool, bool, bool, bool]:
        bold = self._bold > 0
        red = self._red > 0
        blue = self._blue > 0
        underline = self._underline > 0
        hl = self._hl > 0
        for st in self._style_stack:
            if st.get("bold"):
                bold = True
            if st.get("underline"):
                underline = True
            if _is_red(st.get("color")):
                red = True
            if _is_blue(st.get("color")):
                blue = True
            if _is_highlight(st.get("background-color")):
                hl = True
        return bold, red, blue, underline, hl

    def _emit(self, text: str) -> None:
        if not text:
            return
        bold, red, blue, underline, hl = self._flags()
        runs = self.paragraphs[-1]
        if (
            runs
            and runs[-1].bold == bold
            and runs[-1].red == red
            and runs[-1].blue == blue
            and runs[-1].underline == underline
            and runs[-1].highlight == hl
        ):
            runs[-1].text += text
        else:
            runs.append(
                _RichRun(
                    text,
                    bold=bold,
                    red=red,
                    blue=blue,
                    underline=underline,
                    highlight=hl,
                )
            )

    def _new_para(self) -> None:
        if self.paragraphs[-1]:
            self.paragraphs.append([])
        elif len(self.paragraphs) == 1 and not self.paragraphs[0]:
            return
        else:
            self.paragraphs.append([])

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr = {k.lower(): (v or "") for k, v in attrs}
        if tag == "br":
            self._new_para()
            return
        if tag in ("div", "p", "li", "tr", "h1", "h2", "h3", "h4"):
            # Block start: begin a new paragraph when current one already has text
            if self.paragraphs[-1]:
                self.paragraphs.append([])
        if tag in ("b", "strong"):
            self._bold += 1
        if tag == "u":
            self._underline += 1
        if tag == "mark":
            self._hl += 1
        style = _parse_style(attr.get("style", ""))
        # Any tag may carry inline style from contenteditable (incl. <b style="color:...">)
        pushed = False
        if tag == "font":
            color = _parse_css_color(attr.get("color", ""))
            style = {**style, **({"color": color} if color else {})}
        if style or tag in ("span", "font"):
            self._style_stack.append(style)
            pushed = True
            if _is_red(style.get("color")):
                self._red += 1
            if _is_blue(style.get("color")):
                self._blue += 1
            if _is_highlight(style.get("background-color")):
                self._hl += 1
            if style.get("bold"):
                self._bold += 1
            if style.get("underline"):
                self._underline += 1
        # Remember whether this tag pushed a style frame (for matching end tag)
        self._push_flags.append(pushed)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "br":
            return
        pushed = self._push_flags.pop() if self._push_flags else False
        if pushed:
            st = self._style_stack.pop() if self._style_stack else {}
            if _is_red(st.get("color")):
                self._red = max(0, self._red - 1)
            if _is_blue(st.get("color")):
                self._blue = max(0, self._blue - 1)
            if _is_highlight(st.get("background-color")):
                self._hl = max(0, self._hl - 1)
            if st.get("bold"):
                self._bold = max(0, self._bold - 1)
            if st.get("underline"):
                self._underline = max(0, self._underline - 1)
        if tag in ("b", "strong"):
            self._bold = max(0, self._bold - 1)
        if tag == "u":
            self._underline = max(0, self._underline - 1)
        if tag == "mark":
            self._hl = max(0, self._hl - 1)
        if tag in ("div", "p", "li", "tr", "h1", "h2", "h3", "h4"):
            self._new_para()

    def handle_data(self, data: str) -> None:
        self._emit(data)

    def handle_entityref(self, name: str) -> None:
        self._emit(html_lib.unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        self._emit(html_lib.unescape(f"&#{name};"))


def html_to_paragraphs(raw_html: str | None) -> list[list[_RichRun]]:
    text_html = (raw_html or "").strip()
    if not text_html:
        return [[]]
    # Plain text without tags
    if "<" not in text_html:
        return [[_RichRun(text_html)]]
    parser = _HtmlToRuns()
    try:
        parser.feed(text_html)
        parser.close()
    except Exception:
        plain = re.sub(r"<[^>]+>", "", text_html)
        plain = html_lib.unescape(plain.replace("&nbsp;", " ")).strip()
        return [[_RichRun(plain)]] if plain else [[]]
    # Drop trailing empty paragraph
    paras = parser.paragraphs
    while len(paras) > 1 and not paras[-1]:
        paras.pop()
    # Normalize NBSP and strip empty-only paras in the middle carefully:
    cleaned: list[list[_RichRun]] = []
    for runs in paras:
        norm: list[_RichRun] = []
        for r in runs:
            t = r.text.replace("\xa0", " ").replace("\u00a0", " ")
            if t:
                norm.append(
                    _RichRun(
                        t,
                        bold=r.bold,
                        red=r.red,
                        blue=r.blue,
                        underline=r.underline,
                        highlight=r.highlight,
                    )
                )
        cleaned.append(norm)
    # If everything empty, one blank para
    if not cleaned:
        return [[]]
    return cleaned


def plain_to_paragraphs(text: str | None) -> list[list[_RichRun]]:
    t = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not t:
        return [[]]
    return [[_RichRun(line)] for line in t.split("\n")] or [[]]


def _apply_run(run, rich: _RichRun) -> None:
    from docx.enum.text import WD_COLOR_INDEX
    from docx.shared import RGBColor, Pt

    run.text = rich.text
    run.font.size = Pt(11)
    run.font.name = "Calibri"
    if rich.bold:
        run.bold = True
    if rich.underline:
        run.underline = True
    if rich.red:
        run.font.color.rgb = RGBColor(*_NOTE_RED)
    elif rich.blue:
        run.font.color.rgb = RGBColor(*_CUE_BLUE)
    if rich.highlight:
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW


def _fill_cell(cell, paragraphs: list[list[_RichRun]], *, center: bool = False) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    # Clear default paragraph content
    cell.text = ""
    first = True
    for runs in paragraphs:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        if center:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for rich in runs:
            _apply_run(p.add_run(), rich)


def build_lesson_docx_bytes(
    *,
    meta: dict,
    segments: list[dict],
    notes_by_id: dict[int, str],
) -> bytes:
    """segments must already include edited text/html via apply_transcript_edits."""
    _ensure_docx_import()
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(1.6)
    section.right_margin = Cm(1.6)
    section.top_margin = Cm(1.6)
    section.bottom_margin = Cm(1.6)

    brand = doc.add_paragraph()
    brand.alignment = WD_ALIGN_PARAGRAPH.LEFT
    brand.paragraph_format.space_after = Pt(4)
    r = brand.add_run("Listening Ripper X")
    r.bold = True
    r.font.size = Pt(16)
    r.font.color.rgb = RGBColor(0x4A, 0x3F, 0x35)
    r.font.name = "Calibri"

    en = (meta.get("english_title") or "").strip()
    zh = (meta.get("chinese_title") or "").strip()
    title = (meta.get("title") or "").strip()
    if en:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        rr = p.add_run(en)
        rr.bold = True
        rr.font.size = Pt(13)
        rr.font.color.rgb = RGBColor(0x4A, 0x3F, 0x35)
    if zh:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(8)
        rr = p.add_run(f"《{zh}》" if not (zh.startswith("《") and zh.endswith("》")) else zh)
        rr.font.size = Pt(12)
        rr.font.color.rgb = RGBColor(0x8A, 0x7B, 0x6C)
    elif not en and title:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(8)
        rr = p.add_run(title)
        rr.bold = True
        rr.font.size = Pt(13)
        rr.font.color.rgb = RGBColor(0x4A, 0x3F, 0x35)
    else:
        # spacing before table
        if en and not zh:
            brand.paragraph_format.space_after = Pt(4)
            doc.add_paragraph().paragraph_format.space_after = Pt(4)

    headers = ["句子 / Sentence", "英文原句 / Transcript", "学习笔记 / Notes"]
    table = doc.add_table(rows=1 + len(segments), cols=3)
    table.style = "Table Grid"
    table.autofit = False

    # Column widths ≈ 12% / 50% / 38% of usable width (~17.8cm)
    widths = (Cm(2.2), Cm(8.9), Cm(6.7))
    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            cell.width = widths[idx]

    def _shade_header(cell) -> None:
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "F3ECDF")
        shd.set(qn("w:val"), "clear")
        tcPr.append(shd)

    for i, label in enumerate(headers):
        cell = table.rows[0].cells[i]
        _shade_header(cell)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(label)
        run.bold = True
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(0x4A, 0x3F, 0x35)
        run.font.name = "Calibri"

    for row_i, seg in enumerate(segments, start=1):
        sid = int(seg["id"])
        display_n = int(seg.get("display_index") or row_i)
        row = table.rows[row_i]

        # Col 1: 第 N 句 (visible order)
        _fill_cell(row.cells[0], [[_RichRun(f"第 {display_n} 句")]], center=True)

        # Col 2: final transcript (prefer edited_html, else edited/plain text)
        html = seg.get("edited_html")
        if isinstance(html, str) and html.strip():
            paras = html_to_paragraphs(html)
        else:
            text = seg.get("text") or seg.get("edited_text") or seg.get("original_text") or ""
            paras = plain_to_paragraphs(str(text))
        _fill_cell(row.cells[1], paras)

        # Col 3: notes (may be empty — keep row)
        note_html = notes_by_id.get(sid, "")
        note_paras = html_to_paragraphs(note_html) if note_html else [[]]
        # Treat empty / br-only as blank
        has_text = any(r.text.strip() for runs in note_paras for r in runs)
        _fill_cell(row.cells[2], note_paras if has_text else [[]])

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_lesson_docx(
    lesson_id: str,
    *,
    load_lesson,
    lesson_dir,
    parse_srt,
    apply_transcript_edits,
    load_segment_notes,
    load_active_segments=None,
) -> tuple[bytes, str]:
    """Return (docx_bytes, download_filename) for a lesson."""
    meta = load_lesson(lesson_id)
    if not meta:
        raise FileNotFoundError("Lesson not found")
    if callable(load_active_segments):
        segments = load_active_segments(lesson_id)
    else:
        srt = lesson_dir(lesson_id) / meta.get("subtitle", "subtitle.srt")
        segs = parse_srt(srt) if srt.is_file() else []
        segments = apply_transcript_edits(lesson_id, segs)
    notes_by_id = {
        int(n["segment_id"]): n.get("note_html") or ""
        for n in load_segment_notes(lesson_id)
    }
    data = build_lesson_docx_bytes(meta=meta, segments=segments, notes_by_id=notes_by_id)
    return data, safe_docx_filename(meta, lesson_id)
