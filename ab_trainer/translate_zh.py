"""English segment → Chinese translation (OpenAI-compatible API).

Uses the same env vars already documented for bbc_listening_trainer:
  OPENAI_API_KEY / BBC_LISTEN_API_KEY
  OPENAI_BASE_URL / BBC_LISTEN_BASE_URL
  OPENAI_MODEL / BBC_LISTEN_MODEL (default gpt-4o-mini)

Whisper stays in transcribe mode; this is a separate post-step.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Callable

_SYSTEM = """你是英语听力学习助手。把英文字幕译成自然、准确、好懂的中文。
要求：
- 口语化，不要书面腔
- 不要机械逐字译
- 不要扩写成解释或注释
- 每句只输出对应中文，长度与原句相当
- 专有名词可保留英文
只返回 JSON：{"items":[{"id":1,"zh":"..."}, ...]}，不要 markdown。
"""


def _ensure_env_loaded() -> None:
    try:
        from .env_load import load_project_env
        load_project_env(override=True)
    except Exception:
        pass


def translation_available() -> bool:
    _ensure_env_loaded()
    return bool(_read_api_key())


def translation_status() -> dict:
    _ensure_env_loaded()
    key = _read_api_key()
    base = _read_base_url() or ""
    model = _read_model()
    return {
        "available": bool(key),
        "needs_network": True,
        "model": model if key else None,
        "base_url_set": bool(base),
        "base_url": base or "https://api.openai.com/v1",
        "provider": "openai-compatible" if key else None,
        "key_source": _key_source(),
        "key_mask": _mask_key(key) if key else None,
    }


def _mask_key(value: str) -> str:
    v = value.strip()
    if len(v) <= 8:
        return "*" * len(v)
    return f"{v[:4]}****{v[-4:]}"


def _key_source() -> str | None:
    if (os.environ.get("BBC_LISTEN_API_KEY") or "").strip():
        return "BBC_LISTEN_API_KEY"
    if (os.environ.get("OPENAI_API_KEY") or "").strip():
        return "OPENAI_API_KEY"
    return None


def _read_api_key() -> str:
    return (os.environ.get("BBC_LISTEN_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()


def _read_base_url() -> str | None:
    # Prefer BBC_LISTEN_* so Cursor-injected OPENAI_BASE_URL cannot force a foreign gateway.
    raw = (os.environ.get("BBC_LISTEN_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or "").strip()
    return raw or None


def _read_model() -> str:
    return (
        (os.environ.get("BBC_LISTEN_MODEL") or os.environ.get("OPENAI_MODEL") or "gpt-4o-mini").strip()
        or "gpt-4o-mini"
    )


def should_translate_lesson_language(language: str | None, sample_texts: list[str] | None = None) -> bool:
    """Only EN→ZH. Skip Chinese (and other non-English) lessons."""
    code = (language or "").strip().lower()
    if code in ("zh", "chinese", "cmn", "yue", "ja", "japanese", "ko", "korean"):
        return False
    if code in ("en", "english"):
        return True
    blob = " ".join(sample_texts or [])
    if not blob.strip():
        return code in ("", "auto")  # unknown → try only if looks Latin later
    cjk = len(re.findall(r"[\u4e00-\u9fff]", blob))
    latin = len(re.findall(r"[A-Za-z]", blob))
    if cjk >= 10 and cjk >= latin * 0.25:
        return False
    if re.search(r"[\u3040-\u30ff\uac00-\ud7af]", blob):
        return False
    return latin >= 8


def _api_config() -> tuple[str, str | None, str]:
    _ensure_env_loaded()
    api_key = _read_api_key()
    if not api_key:
        raise RuntimeError("未配置 OPENAI_API_KEY / BBC_LISTEN_API_KEY，无法生成中文翻译")
    return api_key, _read_base_url(), _read_model()


def _friendly_http_error(code: int, detail: str) -> str:
    low = (detail or "").lower()
    if code == 401 or "invalid api key" in low or "incorrect api key" in low or "unauthorized" in low:
        src = _key_source() or "API key"
        return (
            "翻译服务认证失败，请检查 API Key"
            f"（当前读取：{src}={_mask_key(_read_api_key())}）。"
            "请在项目根目录 `.env` 写入有效的 BBC_LISTEN_API_KEY 后重启 python3 -m ab_trainer。"
        )
    if code == 403:
        return "翻译暂不可用：服务拒绝访问（403），请检查 API Key 权限或额度"
    if code == 429:
        return "翻译暂不可用：请求过于频繁或额度用尽（429）"
    # Never echo raw key material from provider bodies
    safe = re.sub(r"sk-[A-Za-z0-9_\-]{8,}", "sk-****", detail or "")
    safe = safe.replace("\n", " ").strip()[:180]
    return f"翻译 API 失败 HTTP {code}" + (f"：{safe}" if safe else "")


def _chat_completions(messages: list[dict], *, temperature: float = 0.2) -> dict:
    api_key, base, model = _api_config()
    # Match openai SDK: base_url already includes /v1 (or custom root); append /chat/completions only.
    root = (base or "https://api.openai.com/v1").rstrip("/")
    url = f"{root}/chat/completions"
    body = json.dumps(
        {
            "model": model,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": messages,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(_friendly_http_error(e.code, detail)) from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"翻译 API 无法连接: {e}") from e
    data = json.loads(raw)
    content = (((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "{}"
    return _parse_json(content)


def _parse_json(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
    try:
        data = json.loads(content)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", content, re.S)
        if not m:
            return {}
        try:
            data = json.loads(m.group(0))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}


def translate_segments(
    segments: list[dict],
    *,
    batch_size: int = 12,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict[int, str]:
    """Translate [{id, text}, ...] → {id: zh}. Empty texts skipped."""
    items = []
    for seg in segments:
        try:
            sid = int(seg["id"])
        except (KeyError, TypeError, ValueError):
            continue
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        items.append({"id": sid, "text": text})
    if not items:
        return {}

    out: dict[int, str] = {}
    total = len(items)
    done = 0
    for i in range(0, total, batch_size):
        chunk = items[i : i + batch_size]
        payload = [{"id": c["id"], "en": c["text"]} for c in chunk]
        user = (
            "请翻译以下英文字幕为中文。保持 id 对应。\n"
            + json.dumps(payload, ensure_ascii=False)
        )
        data = _chat_completions(
            [
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": user},
            ]
        )
        raw_items = data.get("items") or data.get("translations") or data.get("blocks") or []
        by_id: dict[int, str] = {}
        if isinstance(raw_items, list):
            for it in raw_items:
                if not isinstance(it, dict):
                    continue
                try:
                    iid = int(it.get("id") if it.get("id") is not None else it.get("segment_id"))
                except (TypeError, ValueError):
                    continue
                zh = (it.get("zh") or it.get("text_zh") or it.get("translation") or it.get("chinese") or "").strip()
                if zh:
                    by_id[iid] = zh
        for c in chunk:
            zh = by_id.get(c["id"])
            if zh:
                out[c["id"]] = zh
            else:
                # Fallback: ask one-by-one if batch missed this id
                one = translate_one(c["text"])
                if one:
                    out[c["id"]] = one
        done = min(total, i + len(chunk))
        if on_progress:
            on_progress(done, total)
    return out


def translate_one(english: str) -> str:
    text = (english or "").strip()
    if not text:
        return ""
    data = _chat_completions(
        [
            {"role": "system", "content": _SYSTEM},
            {
                "role": "user",
                "content": '请翻译这一句英文字幕为中文，返回 JSON：{"items":[{"id":1,"zh":"..."}]}\n'
                + json.dumps([{"id": 1, "en": text}], ensure_ascii=False),
            },
        ]
    )
    raw_items = data.get("items") or []
    if isinstance(raw_items, list) and raw_items:
        it = raw_items[0]
        if isinstance(it, dict):
            return (it.get("zh") or it.get("text_zh") or "").strip()
    if isinstance(data.get("zh"), str):
        return data["zh"].strip()
    return ""
