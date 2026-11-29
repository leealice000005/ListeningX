"""User-defined workout categories (folders)."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .lessons import ROOT

CATEGORIES_PATH = ROOT / "data" / "categories.json"
UNCATEGORIZED_ID = "uncategorized"

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _slug(name: str) -> str:
    s = _SLUG_RE.sub("-", name.strip().lower()).strip("-")
    return (s or "category")[:40]


def _default_store() -> dict:
    now = utc_now_iso()
    return {
        "categories": [
            {
                "id": UNCATEGORIZED_ID,
                "name": "Uncategorized",
                "created_at": now,
                "order": 0,
                "system": True,
            },
            {
                "id": "english",
                "name": "English",
                "created_at": now,
                "order": 1,
                "system": False,
            },
            {
                "id": "chinese",
                "name": "Chinese",
                "created_at": now,
                "order": 2,
                "system": False,
            },
        ]
    }


def _read_raw() -> dict:
    if not CATEGORIES_PATH.is_file():
        store = _default_store()
        _write_raw(store)
        return store
    try:
        data = json.loads(CATEGORIES_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        store = _default_store()
        _write_raw(store)
        return store
    if not isinstance(data, dict) or not isinstance(data.get("categories"), list):
        store = _default_store()
        _write_raw(store)
        return store
    return data


def _write_raw(store: dict) -> None:
    CATEGORIES_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATEGORIES_PATH.write_text(
        json.dumps(store, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def ensure_categories() -> list[dict]:
    """Load categories; ensure Uncategorized + first-run English/Chinese exist."""
    store = _read_raw()
    cats = store["categories"]
    by_id = {c.get("id"): c for c in cats if isinstance(c, dict) and c.get("id")}

    changed = False
    if UNCATEGORIZED_ID not in by_id:
        cats.insert(
            0,
            {
                "id": UNCATEGORIZED_ID,
                "name": "Uncategorized",
                "created_at": utc_now_iso(),
                "order": 0,
                "system": True,
            },
        )
        changed = True
    else:
        unc = by_id[UNCATEGORIZED_ID]
        if not unc.get("system"):
            unc["system"] = True
            changed = True
        if not (unc.get("name") or "").strip():
            unc["name"] = "Uncategorized"
            changed = True

    # First run only: if only Uncategorized exists, seed English/Chinese
    user_cats = [c for c in cats if c.get("id") != UNCATEGORIZED_ID]
    if not user_cats:
        now = utc_now_iso()
        cats.append(
            {"id": "english", "name": "English", "created_at": now, "order": 1, "system": False}
        )
        cats.append(
            {"id": "chinese", "name": "Chinese", "created_at": now, "order": 2, "system": False}
        )
        changed = True

    # Normalize order
    cats.sort(key=lambda c: (int(c.get("order") or 0), c.get("name") or ""))
    for i, c in enumerate(cats):
        if c.get("order") != i:
            c["order"] = i
            changed = True

    if changed:
        store["categories"] = cats
        _write_raw(store)
    return list(cats)


def list_categories() -> list[dict]:
    cats = ensure_categories()
    return [
        {
            "id": c["id"],
            "name": c.get("name") or c["id"],
            "created_at": c.get("created_at"),
            "order": int(c.get("order") or 0),
            "system": bool(c.get("system")),
        }
        for c in cats
    ]


def get_category(category_id: str) -> dict | None:
    for c in list_categories():
        if c["id"] == category_id:
            return c
    return None


def create_category(name: str) -> dict:
    clean = (name or "").strip()
    if not clean:
        raise ValueError("Category name is required")
    if len(clean) > 80:
        raise ValueError("Category name too long")

    cats = ensure_categories()
    lower = clean.lower()
    for c in cats:
        if (c.get("name") or "").strip().lower() == lower:
            raise ValueError("A category with this name already exists")

    base = _slug(clean)
    cat_id = base
    existing = {c["id"] for c in cats}
    n = 2
    while cat_id in existing:
        cat_id = f"{base}-{n}"
        n += 1
    if len(cat_id) < 2:
        cat_id = uuid.uuid4().hex[:10]

    cat = {
        "id": cat_id,
        "name": clean,
        "created_at": utc_now_iso(),
        "order": len(cats),
        "system": False,
    }
    cats.append(cat)
    _write_raw({"categories": cats})
    return {
        "id": cat["id"],
        "name": cat["name"],
        "created_at": cat["created_at"],
        "order": cat["order"],
        "system": False,
    }


def rename_category(category_id: str, name: str) -> dict:
    clean = (name or "").strip()
    if not clean:
        raise ValueError("Category name is required")
    if len(clean) > 80:
        raise ValueError("Category name too long")

    cats = ensure_categories()
    target = None
    for c in cats:
        if c["id"] == category_id:
            target = c
            break
    if not target:
        raise FileNotFoundError("Category not found")

    lower = clean.lower()
    for c in cats:
        if c["id"] != category_id and (c.get("name") or "").strip().lower() == lower:
            raise ValueError("A category with this name already exists")

    target["name"] = clean
    _write_raw({"categories": cats})
    return {
        "id": target["id"],
        "name": target["name"],
        "created_at": target.get("created_at"),
        "order": int(target.get("order") or 0),
        "system": bool(target.get("system")),
    }


def delete_category(category_id: str) -> dict:
    """Delete a category. Workouts must be moved by caller to Uncategorized."""
    if category_id == UNCATEGORIZED_ID:
        raise ValueError("Cannot delete Uncategorized")

    cats = ensure_categories()
    target = next((c for c in cats if c["id"] == category_id), None)
    if not target:
        raise FileNotFoundError("Category not found")
    if target.get("system"):
        raise ValueError("Cannot delete a system category")

    remaining = [c for c in cats if c["id"] != category_id]
    for i, c in enumerate(remaining):
        c["order"] = i
    _write_raw({"categories": remaining})
    return {"ok": True, "deleted_id": category_id, "moved_to": UNCATEGORIZED_ID}


def reorder_categories(ordered_ids: list[str]) -> list[dict]:
    cats = ensure_categories()
    by_id = {c["id"]: c for c in cats}
    seen: list[dict] = []
    for cid in ordered_ids:
        if cid in by_id:
            seen.append(by_id.pop(cid))
    # keep any missing at end
    seen.extend(by_id.values())
    for i, c in enumerate(seen):
        c["order"] = i
    _write_raw({"categories": seen})
    return list_categories()
