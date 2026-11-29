"""Import Reading: text document → Kokoro TTS → audio lesson (paragraph cues)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from .categories import UNCATEGORIZED_ID
from .lessons import create_lesson_from_files, title_from_filename
from .reading_text import extract_reading_document, supported_formats_label, supported_reading_suffix
from .tts_kokoro import READING_VOICES, ensure_kokoro_models, synthesize_to_wav, tts_status, voice_meta
from .url_import import (
    PROCESSING_DIR,
    _check_cancelled,
    _job_dir,
    _set_status,
    _write_job,
    find_ffmpeg,
    get_job,
    utc_now_iso,
)

_reading_threads: dict[str, threading.Thread] = {}


def _fmt_srt_time(sec: float) -> str:
    if sec < 0:
        sec = 0.0
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def paragraphs_to_srt(paragraphs: list[str], durations: list[float]) -> str:
    lines: list[str] = []
    t = 0.0
    for i, (text, dur) in enumerate(zip(paragraphs, durations), start=1):
        start = t
        end = t + max(0.35, float(dur))
        lines.append(str(i))
        lines.append(f"{_fmt_srt_time(start)} --> {_fmt_srt_time(end)}")
        lines.append(text.replace("\n", " ").strip())
        lines.append("")
        t = end
    return "\n".join(lines).rstrip() + "\n"


def _wav_duration(path: Path) -> float:
    try:
        import soundfile as sf

        info = sf.info(str(path))
        if info.duration and info.duration > 0:
            return float(info.duration)
    except Exception:
        pass
    # Fallback: 24kHz mono float/pcm estimate is unreliable; use ffprobe.
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode == 0:
            return max(0.35, float((proc.stdout or "0").strip()))
    except Exception:
        pass
    return 1.0


def _concat_wavs_to_mp3(ffmpeg: Path, wavs: list[Path], dest_mp3: Path) -> Path:
    dest_mp3.parent.mkdir(parents=True, exist_ok=True)
    list_file = dest_mp3.with_suffix(".concat.txt")
    list_file.write_text(
        "".join(f"file '{w.resolve()}'\n" for w in wavs),
        encoding="utf-8",
    )
    cmd = [
        str(ffmpeg),
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_file),
        "-c:a",
        "libmp3lame",
        "-q:a",
        "4",
        str(dest_mp3),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    try:
        list_file.unlink()
    except OSError:
        pass
    if proc.returncode != 0 or not dest_mp3.is_file():
        err = ((proc.stderr or "") + (proc.stdout or "")).strip().splitlines()
        detail = err[-1] if err else f"code {proc.returncode}"
        raise RuntimeError(f"合并音频失败（{detail}）")
    return dest_mp3


def _text_fingerprint(paragraphs: list[str], voice: str) -> str:
    h = hashlib.sha1()
    h.update(voice.encode("utf-8"))
    h.update(b"\0")
    for p in paragraphs:
        h.update(p.encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()[:16]


def start_reading_import(
    *,
    source_path: str,
    title: str | None = None,
    category_id: str | None = None,
    voice: str = "bm_george",
) -> dict:
    path = Path(source_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"文件不存在: {path}")
    if not supported_reading_suffix(path):
        raise ValueError(f"仅支持 {supported_formats_label()}")
    voice = voice_meta(voice)["id"]
    cat = (category_id or UNCATEGORIZED_ID).strip() or UNCATEGORIZED_ID

    job_id = uuid.uuid4().hex[:12]
    job = {
        "job_id": job_id,
        "source": "reading",
        "source_path": str(path.resolve()),
        "title": (title or "").strip() or None,
        "category_id": cat,
        "voice": voice,
        "status": "queued",
        "message": "开始处理阅读材料…",
        "error": None,
        "lesson_id": None,
        "progress_current": 0,
        "progress_total": 0,
        "created_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
        "tts": tts_status(),
    }
    _write_job(job)

    th = threading.Thread(target=_run_reading_job, args=(job_id,), daemon=True)
    _reading_threads[job_id] = th
    th.start()
    return job


def _run_reading_job(job_id: str) -> None:
    job = get_job(job_id)
    if not job:
        return
    out_dir = _job_dir(job_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    para_dir = out_dir / "paragraphs"
    para_dir.mkdir(exist_ok=True)
    started = time.time()
    try:
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found on this Mac")

        _set_status(job, "reading", "正在读取文本…")
        _check_cancelled(job_id)
        doc = extract_reading_document(job["source_path"])
        paragraphs = doc["paragraphs"]
        display_title = (job.get("title") or "").strip() or doc["title"] or title_from_filename(
            Path(job["source_path"]).name
        )
        job["title"] = display_title
        job["paragraph_count"] = len(paragraphs)
        job["char_count"] = doc["char_count"]
        job["word_count"] = doc["word_count"]
        _write_job(job)

        voice = voice_meta(job.get("voice") or "bm_george")["id"]
        total = len(paragraphs)
        job["progress_total"] = total
        _write_job(job)

        if total >= 80:
            _set_status(
                job,
                "reading",
                f"已分成 {total} 段，全书 TTS 可能需要较长时间，请耐心等待…",
                progress_current=0,
            )

        _set_status(job, "downloading_model", "正在准备 TTS 模型…", progress_current=0)
        ensure_kokoro_models(
            progress_cb=lambda msg: _set_status(job, "downloading_model", msg)
        )
        _check_cancelled(job_id)

        wavs: list[Path] = []
        durations: list[float] = []
        for i, text in enumerate(paragraphs, start=1):
            _check_cancelled(job_id)
            _set_status(
                job,
                "synthesizing",
                f"正在生成语音 {i} / {total}…",
                progress_current=i,
                progress_total=total,
            )
            wav_path = para_dir / f"{i:03d}.wav"
            synthesize_to_wav(text, wav_path, voice=voice, speed=1.0)
            wavs.append(wav_path)
            durations.append(_wav_duration(wav_path))

        _set_status(job, "creating", "正在合并音频并创建课程…", progress_current=total)
        audio_mp3 = out_dir / "audio.mp3"
        _concat_wavs_to_mp3(ffmpeg, wavs, audio_mp3)
        srt_path = out_dir / "subtitle.srt"
        srt_path.write_text(paragraphs_to_srt(paragraphs, durations), encoding="utf-8")

        # Persist paragraph map for future per-clip regeneration.
        (out_dir / "paragraphs.json").write_text(
            json.dumps(
                {
                    "voice": voice,
                    "fingerprint": _text_fingerprint(paragraphs, voice),
                    "paragraphs": [
                        {"id": i + 1, "text": p, "wav": f"paragraphs/{i+1:03d}.wav", "duration": durations[i]}
                        for i, p in enumerate(paragraphs)
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        meta = create_lesson_from_files(
            video_src=audio_mp3,
            srt_src=srt_path,
            title=display_title,
            category_id=job.get("category_id"),
            language="en",
            copy_video=True,
            media_kind="audio",
        )
        # Tag as reading lesson + copy paragraph assets into lesson folder.
        from .lessons import lesson_dir, load_lesson, save_lesson

        lesson_id = meta["lesson_id"]
        dest = lesson_dir(lesson_id)
        dest_para = dest / "paragraphs"
        if dest_para.exists():
            shutil.rmtree(dest_para, ignore_errors=True)
        shutil.copytree(para_dir, dest_para)
        shutil.copy2(out_dir / "paragraphs.json", dest / "paragraphs.json")
        meta = load_lesson(lesson_id) or meta
        meta["lesson_kind"] = "reading"
        meta["media_kind"] = "audio"
        meta["tts_engine"] = "kokoro-onnx"
        meta["tts_voice"] = voice
        meta["reading_source"] = job.get("source_path")
        meta["paragraph_count"] = total
        meta["tts_fingerprint"] = _text_fingerprint(paragraphs, voice)
        save_lesson(lesson_id, meta)

        _set_status(
            job,
            "ready",
            "完成",
            lesson_id=lesson_id,
            lesson_title=meta.get("title"),
            error=None,
            elapsed_sec=int(time.time() - started),
            progress_current=total,
            progress_total=total,
            progress_percent=100,
        )
    except Exception as exc:  # noqa: BLE001
        from .url_import import JobCancelled

        if isinstance(exc, JobCancelled) or (get_job(job_id) or {}).get("status") == "cancelled":
            job = get_job(job_id) or job
            _set_status(job, "cancelled", "Cancelled", error="Cancelled")
            return
        msg = str(exc).strip() or "Reading import failed"
        if len(msg) > 280:
            msg = msg[:277] + "..."
        print(f"[READING] error: {msg}", flush=True)
        job = get_job(job_id) or job
        _set_status(job, "error", msg, error=msg)
    finally:
        _reading_threads.pop(job_id, None)


def cancel_reading_import(job_id: str) -> dict:
    job = get_job(job_id)
    if not job:
        raise FileNotFoundError("Job not found")
    if job.get("status") in {"ready", "error", "cancelled"}:
        return job
    _set_status(job, "cancelled", "Cancelled", error="Cancelled")
    return get_job(job_id) or job


def reading_tool_status() -> dict:
    st = tts_status()
    return {
        **st,
        "ffmpeg": bool(find_ffmpeg()),
        "voices": READING_VOICES,
        "formats": [".txt", ".docx", ".pages", ".pdf"],
    }


def pick_reading_file() -> dict:
    """macOS Finder picker for reading documents."""
    script = (
        'POSIX path of (choose file with prompt '
        '"Select a reading document (.pdf / .pages / .txt / .docx)")'
    )
    try:
        proc = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=300,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("File picker timed out") from exc
    except OSError as exc:
        raise RuntimeError(f"File picker failed: {exc}") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        if "User canceled" in err or proc.returncode == 1:
            raise ValueError("Cancelled")
        raise RuntimeError(err or "File picker failed")
    raw = (proc.stdout or "").strip()
    if not raw:
        raise ValueError("Cancelled")
    path = Path(raw).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    if not supported_reading_suffix(path):
        raise ValueError(f"仅支持 {supported_formats_label()}")
    return {
        "path": str(path),
        "name": path.name,
        "size_mb": round(path.stat().st_size / (1024 * 1024), 2),
        "suffix": path.suffix.lower(),
    }


def stage_uploaded_reading(*, filename: str, src_path: Path) -> dict:
    """Copy uploaded reading doc into processing/uploads for import."""
    name = Path(filename or src_path.name).name
    suffix = Path(name).suffix.lower()
    if suffix not in {".txt", ".docx", ".pages", ".pdf"}:
        raise ValueError(f"仅支持 {supported_formats_label()}")
    staging = PROCESSING_DIR / "uploads"
    staging.mkdir(parents=True, exist_ok=True)
    dest = staging / f"{uuid.uuid4().hex[:10]}_{name}"
    shutil.copy2(src_path, dest)
    return {
        "path": str(dest.resolve()),
        "name": name,
        "size_mb": round(dest.stat().st_size / (1024 * 1024), 2),
        "suffix": suffix,
    }
