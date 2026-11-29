"""EN→ZH via local Ollama (qwen3:30b).

No cloud APIs. Talks only to http://127.0.0.1:11434.

A segment may contain one or many English sentences (after merge/edit).
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

OLLAMA_HOST = "http://127.0.0.1:11434"
OLLAMA_MODEL = "qwen3:30b"
# Cold load of 30B can be slow; warm calls are much faster.
TRANSLATE_TIMEOUT_SEC = 180

_PROMPT = """你是一名专业英中翻译。

请完整翻译下面提供的全部英文内容。

英文可能包含一句或多句。

要求：
1. 输入有几句，就完整翻译几句
2. 不得遗漏任何一句或任何主要信息
3. 不得只翻最后一句
4. 不得只翻第一句
5. 保持原文顺序
6. 不总结
7. 不缩写
8. 不解释、不分析、不写思考过程
9. 不要提供多个版本
10. 只输出完整中文译文（可含多句）

英文全文：
{text}
"""

_THINK_BLOCK_RE = re.compile(
    r"<think\b[^>]*>.*?</think\s*>",
    re.IGNORECASE | re.DOTALL,
)
_THINK_CLOSE_RE = re.compile(r"</think\s*>", re.IGNORECASE)
_FINAL_LABEL_RE = re.compile(
    r"(?:^|\n)\s*(?:完整(?:中文)?(?:翻译|译文)|最终(?:的)?(?:翻译|译文|输出)|"
    r"翻译结果|中文译文|最终完整中文译文)\s*[:：]?\s*",
    re.IGNORECASE,
)
_REASONING_HINT_RE = re.compile(
    r"(用户要求|我需要|关键点|可能的翻译|最终翻译|最终输出|检查要求|现在，|首先，|"
    r"所以，我|分析英文|英文句子是|也可以说|不过也可以|常见表达|标准翻译|"
    r"应该是|时间短语|动宾|输出完整|分解句子|确保翻译|确保自然|参考标准|"
    r"为了准确|在中文中|在翻译中|现在直接|必须遵守|不要解释)"
)
_META_PREFIX_RE = re.compile(
    r"^(首先|用户|我需要|确保|检查|参考|为了|在中文|在翻译|现在|分解|"
    r"可能|关键词|也可以|不过|常见|标准|应该|英文原句|完整翻译|最终)"
)


class OllamaTranslateError(RuntimeError):
    def __init__(self, message: str, *, code: str = "error"):
        super().__init__(message)
        self.code = code


def ollama_reachable(timeout: float = 2.0) -> bool:
    try:
        req = urllib.request.Request(f"{OLLAMA_HOST}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= getattr(resp, "status", 200) < 300
    except Exception:
        return False


def qwen_model_installed(timeout: float = 3.0) -> bool:
    try:
        req = urllib.request.Request(f"{OLLAMA_HOST}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return False
    names = []
    for m in data.get("models") or []:
        if isinstance(m, dict) and m.get("name"):
            names.append(str(m["name"]))
    for n in names:
        if n == OLLAMA_MODEL or n.startswith(OLLAMA_MODEL + "-") or n.startswith("qwen3:30b"):
            return True
    return False


def ollama_status() -> dict:
    reachable = ollama_reachable()
    installed = qwen_model_installed() if reachable else False
    return {
        "available": bool(reachable and installed),
        "reachable": reachable,
        "model": OLLAMA_MODEL,
        "model_installed": installed,
        "host": OLLAMA_HOST,
        "needs_network": False,
        "provider": "ollama-local",
        "generation_enabled": bool(reachable and installed),
    }


def strip_thinking(text: str) -> str:
    """Remove Qwen3 think blocks; keep only the final answer region."""
    if not text:
        return ""
    s = str(text)
    if _THINK_BLOCK_RE.search(s):
        s = _THINK_BLOCK_RE.sub("", s)
    elif _THINK_CLOSE_RE.search(s):
        # Keep ONLY content after the last </think>
        s = _THINK_CLOSE_RE.split(s)[-1]
    s = re.sub(r"<think\b[^>]*>", "", s, flags=re.IGNORECASE)
    return s.strip()


def _looks_like_chinese(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


def _cjk_ratio(text: str) -> float:
    if not text:
        return 0.0
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    return cjk / max(1, len(text.strip()))


def _cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text or ""))


def _en_sentence_marks(text: str | None) -> int:
    return len(re.findall(r"[.!?]+", text or ""))


def _zh_sentence_marks(text: str | None) -> int:
    return len(re.findall(r"[。！？!?]+", text or ""))


def _clean_candidate(line: str) -> str:
    s = (line or "").strip()
    # Peel bullet / dash prefixes from CoT checklists
    s = re.sub(r"^[-•*]\s*", "", s)
    # Peel label prefixes repeatedly (CoT often wraps the real sentence).
    for _ in range(4):
        nxt = re.sub(
            r"^(最终(的)?(翻译|译文|输出)|翻译结果|译文|翻译|输出|应该是|可以是|也可以是|"
            r"完整(中文)?(翻译|译文)|中文译文)\s*[:：\-—]?\s*",
            "",
            s,
        ).strip()
        if nxt == s:
            break
        s = nxt
    # Only unwrap when the ENTIRE string is one outer quote pair (keep inner “…”).
    m = re.fullmatch(r'[「“"](.+)[」”"]', s, flags=re.DOTALL)
    if m:
        s = m.group(1).strip()
    return s.strip()


def _is_meta_or_reasoning(text: str) -> bool:
    s = (text or "").strip()
    if not s:
        return True
    if _REASONING_HINT_RE.search(s):
        return True
    if _META_PREFIX_RE.match(s):
        return True
    # Checklist / requirement lines
    if re.search(r"(必须|不得|不要|禁止).{0,12}(翻译|省略|解释|分析|输出)", s):
        return True
    # English-heavy gloss lines: ` - "foo"：中文`
    if re.search(r'[A-Za-z]{4,}', s) and _cjk_ratio(s) < 0.55:
        return True
    return False


def _is_translation_candidate(text: str, *, min_cjk: int = 2) -> bool:
    s = _clean_candidate(text)
    if len(s) < 2 or len(s) > 8000:
        return False
    if not _looks_like_chinese(s):
        return False
    if _is_meta_or_reasoning(s):
        return False
    if _cjk_count(s) < min_cjk:
        return False
    # Allow Chinese quotes inside real translations (e.g. 其名意为“宗教学生”).
    if _cjk_ratio(s) < 0.40:
        return False
    return True


def _min_zh_chars_for_english(english: str | None) -> int:
    """Soft lower bound so we prefer full-sentence Chinese over 2–3 word fragments."""
    if not english:
        return 6
    words = re.findall(r"[A-Za-z0-9']+", english)
    # ~0.6 CJK per English word; floor 6, soft cap 200 (merged multi-sentence segments).
    return max(6, min(200, max(1, int(len(words) * 0.6) + 2)))


def _take_zh_block(text: str) -> str:
    """From a region, keep leading translation lines; stop at meta/English digressions."""
    lines_out: list[str] = []
    for ln in (text or "").splitlines():
        raw = ln.strip()
        if not raw:
            if lines_out:
                # blank line after we already started: keep going for multi-para ZH
                continue
            continue
        cand = _clean_candidate(raw)
        if _is_translation_candidate(cand, min_cjk=2):
            lines_out.append(cand)
            continue
        # Stop once translation block ends (don't append trailing CoT)
        if lines_out:
            break
    return "".join(lines_out) if lines_out else ""


def extract_final_zh(text: str, *, english: str | None = None) -> str:
    """Extract the FULL Chinese translation (one or many sentences).

    Root cause of prior leakage: candidates containing Chinese quotes “…” were
    rejected, so the real multi-clause translation was discarded and a short
    CoT fragment (or a single checklist line) was saved instead.
    """
    raw = strip_thinking(text)
    if not raw:
        return ""

    min_cjk = _min_zh_chars_for_english(english)
    candidates: list[str] = []

    # 1) Prefer text after the last explicit "完整翻译/最终译文" label
    label_parts = _FINAL_LABEL_RE.split(raw)
    if len(label_parts) > 1:
        after = label_parts[-1].strip()
        block = _take_zh_block(after)
        if block:
            candidates.append(block)
        # Also try first non-empty paragraph of after-label region as one blob
        compact_after = re.sub(r"\s+", " ", after).strip()
        if _is_translation_candidate(compact_after, min_cjk=min(min_cjk, 8)):
            candidates.append(_clean_candidate(compact_after))

    # 2) Whole response as one blob (when model actually obeyed "only translation")
    compact = re.sub(r"\s+", " ", raw).strip()
    if _is_translation_candidate(compact, min_cjk=min_cjk):
        candidates.append(_clean_candidate(compact))

    # 3) Per-line candidates (allow quotes; reject meta). Also join consecutive good lines.
    good_run: list[str] = []
    for ln in raw.splitlines():
        cand = _clean_candidate(ln)
        if _is_translation_candidate(cand, min_cjk=2):
            good_run.append(cand)
            candidates.append(cand)
        else:
            if len(good_run) >= 2:
                candidates.append("".join(good_run))
            good_run = []
    if len(good_run) >= 2:
        candidates.append("".join(good_run))

    # Deduplicate while preserving order
    uniq: list[str] = []
    seen: set[str] = set()
    for c in candidates:
        c = _clean_candidate(c)
        if not c or c in seen:
            continue
        seen.add(c)
        uniq.append(c)
    candidates = uniq

    if not candidates:
        return ""

    long_enough = [c for c in candidates if _cjk_count(c) >= min_cjk]
    pool = long_enough if long_enough else candidates
    # Prefer more Chinese chars, then more sentence marks, then higher CJK ratio.
    best = max(
        pool,
        key=lambda c: (_cjk_count(c), _zh_sentence_marks(c), _cjk_ratio(c), len(c)),
    )
    return best


def _warn_if_incomplete(english: str, zh: str) -> None:
    en_len = len(english or "")
    zh_len = len(zh or "")
    es = _en_sentence_marks(english)
    zs = _zh_sentence_marks(zh)
    # Heuristic only — log warning, do not discard.
    if en_len >= 180 and zh_len < max(40, int(en_len * 0.25)):
        print(
            f"[OLLAMA_ZH] warning possible incomplete translation "
            f"en_len={en_len} zh_len={zh_len} en_marks={es} zh_marks={zs}",
            flush=True,
        )
    elif es >= 2 and zs <= 1 and zh_len < max(40, int(en_len * 0.35)):
        print(
            f"[OLLAMA_ZH] warning possible incomplete translation "
            f"en_len={en_len} zh_len={zh_len} en_marks={es} zh_marks={zs}",
            flush=True,
        )


def translate_english_to_zh(english: str, *, timeout: float = TRANSLATE_TIMEOUT_SEC) -> str:
    """Translate one English segment (1+ sentences) via local qwen3:30b."""
    text = (english or "").strip()
    if not text:
        raise OllamaTranslateError("没有可翻译的英文", code="empty")
    if len(text) > 8000:
        text = text[:8000]

    print(
        f"[ZH translate ollama input] character_count={len(text)} text={text!r}",
        flush=True,
    )

    if not ollama_reachable(timeout=2.0):
        raise OllamaTranslateError("本地翻译暂不可用", code="unreachable")
    if not qwen_model_installed(timeout=3.0):
        raise OllamaTranslateError("未找到 qwen3:30b", code="model_missing")

    prompt = _PROMPT.format(text=text)
    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "think": False,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是专业英中翻译。输入可能是一句或多句英文。"
                    "必须按顺序完整翻译全部内容，不得只翻第一句或最后一句。"
                    "禁止输出思考、分析、解释、英文原文；只输出完整中文译文。"
                ),
            },
            {
                "role": "user",
                "content": (
                    "/no_think\n"
                    f"{prompt}\n"
                    "现在直接输出完整中文译文（可含多句）："
                ),
            },
        ],
        "options": {
            "temperature": 0.1,
            "num_predict": 2048,
        },
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        _ = detail
        if exc.code == 404:
            raise OllamaTranslateError("未找到 qwen3:30b", code="model_missing") from exc
        raise OllamaTranslateError(
            f"本地翻译暂不可用 ({exc.code})", code="http_error"
        ) from exc
    except TimeoutError as exc:
        raise OllamaTranslateError("翻译超时，请重试", code="timeout") from exc
    except urllib.error.URLError as exc:
        reason = str(getattr(exc, "reason", exc) or exc)
        if "timed out" in reason.lower() or "timeout" in reason.lower():
            raise OllamaTranslateError("翻译超时，请重试", code="timeout") from exc
        raise OllamaTranslateError("本地翻译暂不可用", code="unreachable") from exc
    except Exception as exc:  # noqa: BLE001
        msg = str(exc).lower()
        if "timed out" in msg or "timeout" in msg:
            raise OllamaTranslateError("翻译超时，请重试", code="timeout") from exc
        raise OllamaTranslateError("本地翻译暂不可用", code="error") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise OllamaTranslateError("本地翻译返回无效数据", code="bad_response") from exc

    if isinstance(data.get("error"), str) and data["error"].strip():
        err = data["error"].strip()
        if "not found" in err.lower():
            raise OllamaTranslateError("未找到 qwen3:30b", code="model_missing")
        raise OllamaTranslateError("本地翻译暂不可用", code="error")

    msg = data.get("message") if isinstance(data.get("message"), dict) else {}
    content = (msg.get("content") or data.get("response") or "").strip()
    # Never use the thinking field as translation.
    zh = extract_final_zh(content, english=text)
    print(
        f"[OLLAMA_ZH] raw_len={len(content)} zh_len={len(zh)} "
        f"en_marks={_en_sentence_marks(text)} zh_marks={_zh_sentence_marks(zh)} "
        f"zh={zh[:400]!r}",
        flush=True,
    )
    if not zh:
        raise OllamaTranslateError("翻译结果异常，请重试", code="bad_result")
    _warn_if_incomplete(text, zh)
    if len(zh) > 8000:
        zh = zh[:8000].rstrip()
    return zh
