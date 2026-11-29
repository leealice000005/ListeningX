"""Extract plain English paragraphs from .txt / .docx / .pages / .pdf for Reading TTS."""

from __future__ import annotations

import re
from pathlib import Path

_SUPPORTED = {".txt", ".docx", ".pages", ".pdf"}
_FORMATS_LABEL = ".txt / .docx / .pages / .pdf"
_WS_RE = re.compile(r"[ \t\u00a0\u2028\u2029]+")
_MULTI_NL = re.compile(r"\n{3,}")
_BBC_EXTERNAL = re.compile(r",\s*external\b", re.I)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[\"'“‘A-Z0-9])")
# Soft max length per reading cue (TTS + study row).
_MAX_CUE_CHARS = 700


def supported_reading_suffix(path: Path | str) -> bool:
    return Path(path).suffix.lower() in _SUPPORTED


def supported_formats_label() -> str:
    return _FORMATS_LABEL


def normalize_paragraph_text(text: str) -> str:
    t = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    t = t.replace("\u2028", "\n").replace("\u2029", "\n")
    t = _BBC_EXTERNAL.sub("", t)
    t = _WS_RE.sub(" ", t)
    t = _MULTI_NL.sub("\n\n", t)
    return t.strip()


def split_sentences(text: str) -> list[str]:
    raw = normalize_paragraph_text((text or "").replace("\n", " "))
    if not raw:
        return []
    parts = _SENT_SPLIT_RE.split(raw)
    return [normalize_paragraph_text(p) for p in parts if normalize_paragraph_text(p)]


def chunk_by_sentences(text: str, *, max_chars: int = _MAX_CUE_CHARS) -> list[str]:
    """Group sentences into study-sized cues (needed for PDF novels without blank lines)."""
    sentences = split_sentences(text)
    if not sentences:
        return []
    out: list[str] = []
    buf = ""
    for sent in sentences:
        if not buf:
            buf = sent
            continue
        if len(buf) + 1 + len(sent) <= max_chars:
            buf = f"{buf} {sent}"
        else:
            out.append(buf)
            buf = sent
    if buf:
        out.append(buf)
    return out


def split_paragraphs(text: str) -> list[str]:
    """Split on blank lines; re-chunk oversized / PDF-like blobs by sentences."""
    raw = normalize_paragraph_text(text)
    if not raw:
        return []
    parts = re.split(r"\n\s*\n", raw)
    blocks: list[str] = []
    for p in parts:
        p = normalize_paragraph_text(p.replace("\n", " "))
        if not p:
            continue
        # Drop ultra-short chrome (page numbers / lone labels) unless it looks useful.
        if len(p) < 8 and not re.search(r"[.!?]", p):
            continue
        blocks.append(p)

    # PDFs often become 1–3 giant blobs — force sentence chunking.
    total = sum(len(b) for b in blocks)
    if len(blocks) <= 8 and total > 4000:
        return chunk_by_sentences(" ".join(blocks), max_chars=_MAX_CUE_CHARS)

    out: list[str] = []
    for b in blocks:
        if len(b) > int(_MAX_CUE_CHARS * 1.4):
            out.extend(chunk_by_sentences(b, max_chars=_MAX_CUE_CHARS))
        else:
            out.append(b)
    return out


def extract_text_from_txt(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "utf-16", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def extract_text_from_docx(path: Path) -> str:
    try:
        from docx import Document  # type: ignore
    except ImportError as exc:
        raise RuntimeError("需要 python-docx 才能读取 .docx（pip install python-docx）") from exc
    doc = Document(str(path))
    paras = [normalize_paragraph_text(p.text) for p in doc.paragraphs]
    return "\n\n".join(p for p in paras if p)


def extract_text_from_pages(path: Path) -> str:
    """Read modern Apple Pages (.pages zip + IWA) via python-pages.

    This Mac may not have Pages.app; AppleScript export is not required.
    """
    import sys

    print(f"[Reading env] sys.executable={sys.executable}", flush=True)
    try:
        from pages import Document  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "无法读取 Pages 文件：缺少 python-pages"
            f"（当前 Python: {sys.executable}）。"
            "请用项目 .venv 启动 Listening X。"
        ) from exc
    doc = Document(str(path))
    paras = [normalize_paragraph_text(getattr(p, "text", "") or "") for p in doc.paragraphs]
    return "\n\n".join(p for p in paras if p)


def extract_text_from_pdf(path: Path) -> str:
    """Extract text from a text-based PDF (not OCR for image-only scans)."""
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "需要 pypdf 才能读取 PDF（在项目 .venv 中: pip install pypdf）"
        ) from exc

    reader = PdfReader(str(path))
    if getattr(reader, "is_encrypted", False):
        try:
            reader.decrypt("")
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("PDF 已加密，无法读取") from exc

    pages: list[str] = []
    for page in reader.pages:
        try:
            raw = page.extract_text() or ""
        except Exception:  # noqa: BLE001
            raw = ""
        # De-hyphenate line wraps: "some-\nthing" → "something"
        raw = re.sub(r"-\n\s*", "", raw)
        # Keep blank lines as paragraph hints; collapse single newlines to spaces.
        lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        rebuilt: list[str] = []
        buf: list[str] = []
        for line in lines:
            s = line.strip()
            if not s:
                if buf:
                    rebuilt.append(" ".join(buf))
                    buf = []
                rebuilt.append("")
            else:
                buf.append(s)
        if buf:
            rebuilt.append(" ".join(buf))
        page_text = "\n".join(rebuilt).strip()
        if page_text:
            pages.append(page_text)

    text = "\n\n".join(pages)
    if not text.strip():
        raise RuntimeError(
            "PDF 未能提取到文字（可能是纯扫描图片版）。请换可复制文字的 PDF，或先导出为 .txt/.docx"
        )
    return text


def extract_reading_document(path: Path | str) -> dict:
    """Return {title, paragraphs, char_count, word_count, source}."""
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"文件不存在: {path}")
    suffix = path.suffix.lower()
    if suffix not in _SUPPORTED:
        raise RuntimeError(f"暂不支持 {suffix or '无扩展名'}（支持 {_FORMATS_LABEL}）")

    if suffix == ".txt":
        text = extract_text_from_txt(path)
    elif suffix == ".docx":
        text = extract_text_from_docx(path)
    elif suffix == ".pdf":
        text = extract_text_from_pdf(path)
    else:
        text = extract_text_from_pages(path)

    paragraphs = split_paragraphs(text)
    if not paragraphs:
        raise RuntimeError("未能从文件中提取到英文正文")

    full = "\n\n".join(paragraphs)
    # Clean Z-library style suffixes from stem for display title.
    title = path.stem.strip() or "Reading"
    title = re.sub(
        r"\s*\((?:z-library|1lib|z-lib|zlib)[^)]*\)\s*",
        " ",
        title,
        flags=re.I,
    )
    title = re.sub(r"\s+", " ", title).strip() or path.stem.strip() or "Reading"
    return {
        "title": title,
        "paragraphs": paragraphs,
        "char_count": len(full),
        "word_count": len(re.findall(r"[A-Za-z0-9']+", full)),
        "source": str(path),
        "suffix": suffix,
    }
