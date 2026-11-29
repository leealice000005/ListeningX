#!/usr/bin/env python3
"""Extract flashcard stills from visual_cues.json using FFmpeg (no shell string)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
DEFAULT_CUES = ROOT / "data" / "visual_cues.json"
DEFAULT_SRT_SEGMENTS = PROJECT / "output" / "subtitle_segments.json"
OUT_IMAGES = PROJECT / "output" / "flashcards" / "images"
OUT_JSON = ROOT / "data" / "flashcards.json"

PAD_BEFORE = 0.5
PAD_AFTER = 0.7
VIDEO_DURATION = 89.728


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(
            "Command failed:\n"
            + " ".join(cmd)
            + "\n"
            + (r.stderr[-1500:] if r.stderr else "")
        )


def load_segment_times(path: Path) -> dict[int, tuple[float, float]]:
    if not path.is_file():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    out: dict[int, tuple[float, float]] = {}
    for row in rows:
        sid = int(row["id"])
        out[sid] = (float(row["start_time"]), float(row["end_time"]))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build image flashcards from visual cues")
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--cues", type=Path, default=DEFAULT_CUES)
    parser.add_argument("--segments", type=Path, default=DEFAULT_SRT_SEGMENTS)
    parser.add_argument("--out-images", type=Path, default=OUT_IMAGES)
    parser.add_argument("--out-json", type=Path, default=OUT_JSON)
    args = parser.parse_args(argv)

    video = args.video.expanduser().resolve()
    cues_path = args.cues.expanduser().resolve()
    if not video.is_file():
        print(f"Video not found: {video}", file=sys.stderr)
        return 1
    if not cues_path.is_file():
        print(f"Cues not found: {cues_path}", file=sys.stderr)
        return 1

    cues_data = json.loads(cues_path.read_text(encoding="utf-8"))
    cues = cues_data.get("cues") or []
    seg_times = load_segment_times(args.segments.expanduser().resolve())

    out_images = args.out_images.expanduser().resolve()
    out_images.mkdir(parents=True, exist_ok=True)

    cards = []
    for i, cue in enumerate(cues, start=1):
        cue_time = float(cue["cue_time"])
        seg_id = int(cue["segment_id"])
        if seg_id in seg_times:
            start_t, end_t = seg_times[seg_id]
        else:
            start_t = max(0.0, cue_time - 2.0)
            end_t = cue_time + 2.0

        clip_start = max(0.0, start_t - PAD_BEFORE)
        clip_end = min(VIDEO_DURATION, end_t + PAD_AFTER)

        stem = f"{i:03d}"
        image_name = f"{stem}.jpg"
        image_path = out_images / image_name
        rel_image = f"output/flashcards/images/{image_name}"

        # Accurate single-frame extract
        run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{cue_time:.3f}",
                "-i",
                str(video),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(image_path),
            ]
        )

        # Simple difficulty heuristic for MVP
        n_kw = len(cue.get("keywords") or [])
        difficulty = "easy" if n_kw <= 4 else "medium" if n_kw <= 6 else "hard"

        cards.append(
            {
                "card_id": i,
                "image_path": rel_image,
                "cue_time": cue_time,
                "start_time": round(clip_start, 3),
                "end_time": round(clip_end, 3),
                "segment_id": seg_id,
                "visual_concept": cue.get("visual_concept", ""),
                "keywords": cue.get("keywords") or [],
                "chunks": cue.get("chunks") or [],
                "sentence_frame": cue.get("sentence_frame", ""),
                "bbc_text": cue.get("bbc_text", ""),
                "difficulty": difficulty,
                "starred": False,
            }
        )
        print(f"OK {image_name}  t={cue_time:.3f}  seg={seg_id}")

    payload = {
        "piece_id": cues_data.get("piece_id"),
        "title": cues_data.get("title"),
        "pad_before": PAD_BEFORE,
        "pad_after": PAD_AFTER,
        "cards": cards,
    }
    out_json = args.out_json.expanduser().resolve()
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_json} ({len(cards)} cards)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
