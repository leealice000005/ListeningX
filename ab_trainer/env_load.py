"""Minimal project .env loader (stdlib only).

Loads `<repo>/.env` into os.environ. Values in `.env` override the process
environment so Cursor-injected OPENAI_* keys cannot silently win over a
project-local translation key.
"""

from __future__ import annotations

import os
from pathlib import Path

_LOADED = False


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_project_env(*, override: bool = True) -> Path | None:
    """Parse KEY=VALUE lines from project `.env`. Returns path if loaded."""
    global _LOADED
    path = project_root() / ".env"
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        if not key:
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        if not override and key in os.environ:
            continue
        os.environ[key] = val
    _LOADED = True
    return path


def mask_secret(value: str | None) -> str:
    if not value:
        return "<empty>"
    v = value.strip()
    if len(v) <= 8:
        return "*" * len(v)
    return f"{v[:4]}****{v[-4:]}"
