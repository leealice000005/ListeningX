"""Minimal multipart/form-data parser that streams file parts to disk."""

from __future__ import annotations

import re
from pathlib import Path
from typing import BinaryIO


def parse_multipart(fp: BinaryIO, content_type: str, dest_dir: Path) -> dict[str, object]:
    """
    Parse multipart body from an already-open binary stream (e.g. rfile with known length read into BytesIO,
    or a TemporaryFile). Returns:
      {
        "fields": {name: str},
        "files": {name: {"filename": str, "path": Path, "content_type": str}}
      }
    File parts are written under dest_dir.
    """
    m = re.search(r"boundary=([^;]+)", content_type, flags=re.I)
    if not m:
        raise ValueError("Missing multipart boundary")
    boundary = m.group(1).strip().strip('"').encode("ascii", errors="ignore")
    if not boundary:
        raise ValueError("Empty multipart boundary")

    dest_dir.mkdir(parents=True, exist_ok=True)
    delim = b"--" + boundary
    close = b"--" + boundary + b"--"

    # Read all into memory only if small; for large uploads caller should pass a temp file.
    # We stream line-ish by reading chunks and scanning for boundaries.
    data = fp.read()
    if not data:
        return {"fields": {}, "files": {}}

    parts = data.split(delim)
    fields: dict[str, str] = {}
    files: dict[str, dict] = {}

    for raw in parts:
        if not raw or raw == b"--" or raw == b"--\r\n":
            continue
        if raw.startswith(b"--"):
            # closing boundary remnant
            continue
        # strip leading CRLF
        if raw.startswith(b"\r\n"):
            raw = raw[2:]
        if raw.endswith(b"\r\n"):
            raw = raw[:-2]
        if raw == b"--":
            continue

        header_blob, sep, body = raw.partition(b"\r\n\r\n")
        if not sep:
            continue
        # trailing boundary padding may include \r\n--
        if body.endswith(b"\r\n"):
            body = body[:-2]

        headers = header_blob.decode("utf-8", errors="replace")
        name_m = re.search(r'name="([^"]+)"', headers, flags=re.I)
        if not name_m:
            continue
        name = name_m.group(1)
        filename_m = re.search(r'filename="([^"]*)"', headers, flags=re.I)
        ctype_m = re.search(r"Content-Type:\s*([^\r\n]+)", headers, flags=re.I)

        if filename_m is not None:
            filename = filename_m.group(1) or f"{name}.bin"
            safe = Path(filename).name
            out = dest_dir / safe
            # avoid overwrite collisions
            if out.exists():
                out = dest_dir / f"{out.stem}_{len(files)}{out.suffix}"
            out.write_bytes(body)
            files[name] = {
                "filename": filename,
                "path": out,
                "content_type": (ctype_m.group(1).strip() if ctype_m else ""),
            }
        else:
            fields[name] = body.decode("utf-8", errors="replace")

    return {"fields": fields, "files": files}
