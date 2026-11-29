from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyze import analyze_blocks
from .parse import load_transcript
from .plan import write_listening_plan
from .practice import build_all_practice
from .report import write_listening_report
from .segment import segment_cues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bbc-listen",
        description="BBC Listening Trainer — transcript → listening_report.md + listening_plan.md",
    )
    parser.add_argument("transcript", help="Path to .txt / .srt / .vtt")
    parser.add_argument(
        "-o",
        "--out-dir",
        default="output",
        help="Output directory (default: ./output)",
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help="Optional: enrich Chinese gist / tips via OpenAI-compatible API",
    )
    parser.add_argument("--model", default=None, help="LLM model name (with --llm)")
    parser.add_argument("--max-sentences", type=int, default=4)
    parser.add_argument("--max-words", type=int, default=55)
    args = parser.parse_args(argv)

    path = Path(args.transcript)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        return 1

    cues = load_transcript(path)
    if not cues:
        print("No cues/sentences found in transcript.", file=sys.stderr)
        return 1

    blocks = segment_cues(
        cues,
        max_sentences=args.max_sentences,
        max_words=args.max_words,
    )
    blocks = analyze_blocks(blocks)

    mode = "rules"
    if args.llm:
        from .llm import enrich_with_llm

        blocks = enrich_with_llm(blocks, model=args.model)
        mode = "rules+llm"

    practices = build_all_practice(blocks)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = write_listening_report(
        blocks,
        practices,
        out_dir / "listening_report.md",
        source=str(path),
        mode=mode,
    )
    plan = write_listening_plan(
        blocks,
        out_dir / "listening_plan.md",
        source=str(path),
    )

    print(f"Blocks: {len(blocks)} ({mode})")
    print(f"Wrote {report}")
    print(f"Wrote {plan}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
