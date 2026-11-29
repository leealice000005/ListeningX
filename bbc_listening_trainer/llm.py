from __future__ import annotations

import json
import os
import re
from typing import Any

from .models import ListeningBlock

_SYSTEM = """You help Chinese learners understand BBC English by ear.
For each transcript block, return JSON only (no markdown) with key "blocks": an array.
Each item:
{
  "index": int,
  "chinese_gist": "1-2句中文大意，口语化",
  "about": "这一段在讲什么（短中文）",
  "key_phrases": ["最多5个真正影响听懂的词/词组"],
  "listening_tips": ["连读/弱读/吞音/重音等具体提示，中文，最多4条"],
  "collocations": ["固定搭配，可空"],
  "difficulty_tags": ["vocabulary|linking|reduction|weak_form|fast_speech|accent|long_sentence|unfamiliar_collocation"]
}
Rules:
- Do NOT explain easy words (the, said, people, police as basic nouns unless in a hard phrase).
- Prefer listening-relevant tips over translation notes.
- Keep key_phrases ≤ 5.
"""


def llm_available() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("BBC_LISTEN_API_KEY"))


def enrich_with_llm(
    blocks: list[ListeningBlock],
    *,
    model: str | None = None,
) -> list[ListeningBlock]:
    """Optional enrichment. Requires openai package + API key."""
    try:
        from openai import OpenAI
    except ImportError as e:
        raise RuntimeError(
            "LLM mode needs optional dependency: pip install 'bbc-listening-trainer[llm]' "
            "or: pip install openai"
        ) from e

    api_key = os.environ.get("BBC_LISTEN_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Set OPENAI_API_KEY or BBC_LISTEN_API_KEY for --llm")

    base_url = os.environ.get("OPENAI_BASE_URL") or os.environ.get("BBC_LISTEN_BASE_URL")
    client_kwargs: dict[str, Any] = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    client = OpenAI(**client_kwargs)
    model = model or os.environ.get("BBC_LISTEN_MODEL") or os.environ.get("OPENAI_MODEL") or "gpt-4o-mini"

    # batch to keep prompts small
    out: list[ListeningBlock] = []
    batch_size = 8
    for i in range(0, len(blocks), batch_size):
        chunk = blocks[i : i + batch_size]
        payload = [
            {
                "index": b.index,
                "text": b.text,
                "start": b.start,
                "end": b.end,
                "rule_tags": b.difficulty_tags,
                "rule_keys": b.key_phrases,
            }
            for b in chunk
        ]
        user = (
            "Enrich these BBC listening blocks. Return JSON with key blocks.\n"
            + json.dumps(payload, ensure_ascii=False)
        )
        resp = client.chat.completions.create(
            model=model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": user},
            ],
        )
        content = resp.choices[0].message.content or "{}"
        data = _parse_json(content)
        by_index = {int(item["index"]): item for item in data.get("blocks", []) if "index" in item}
        for b in chunk:
            item = by_index.get(b.index)
            if not item:
                out.append(b)
                continue
            b.chinese_gist = str(item.get("chinese_gist") or b.chinese_gist)
            b.about = str(item.get("about") or b.about)
            if item.get("key_phrases"):
                b.key_phrases = [str(x) for x in item["key_phrases"][:5]]
                b.hard_words = b.key_phrases[:4]
            if item.get("listening_tips"):
                b.listening_tips = [str(x) for x in item["listening_tips"][:6]]
            if item.get("collocations") is not None:
                b.collocations = [str(x) for x in item["collocations"][:5]]
            if item.get("difficulty_tags"):
                allowed = {
                    "vocabulary",
                    "linking",
                    "reduction",
                    "weak_form",
                    "fast_speech",
                    "accent",
                    "long_sentence",
                    "unfamiliar_collocation",
                }
                tags = [str(t) for t in item["difficulty_tags"] if t in allowed]
                # merge with rule tags that need audio timing
                for t in b.difficulty_tags:
                    if t == "fast_speech" and t not in tags:
                        tags.append(t)
                b.difficulty_tags = sorted(set(tags))
            out.append(b)
    return out


def _parse_json(content: str) -> dict[str, Any]:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", content, re.S)
        if m:
            return json.loads(m.group(0))
        return {"blocks": []}
