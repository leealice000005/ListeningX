"""Import workout from URL — stable local pipeline (Mac).

URL → yt-dlp MP4 → ffmpeg 16kHz mono WAV → whisper-cli (small.en) → SRT → Workout

Does NOT use Buzz GUI or Buzz Qt/Python CLI.
"""

from __future__ import annotations

import json
import math
import os
import re
import select
import signal
import shutil
import subprocess
import threading
import time
import urllib.request
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from .lessons import ROOT, create_lesson_from_files, title_from_filename
from .audio_url import (
    download_audio_file,
    is_bbc_audio_play_url,
    is_bbc_learning_english_url,
    is_bbc_programmes_episode_url,
    is_bbc_sounds_live_url,
    is_direct_audio_url,
    resolve_audio_source,
    should_try_audio_page,
)

PROCESSING_DIR = ROOT / "data" / "processing"
MODELS_DIR = ROOT / "data" / "models"

_URL_RE = re.compile(r"^https?://", re.I)
_YT_DLP_CANDIDATES = ("yt-dlp", "/opt/homebrew/bin/yt-dlp", "/usr/local/bin/yt-dlp")
_COOKIE_BROWSERS = ("chrome", "safari", "firefox", "edge", "brave", "chromium")
_COOKIE_PREF_PATH = ROOT / "data" / "ytdlp_cookies_pref.json"
_COOKIE_FILE_CANDIDATES = (
    ROOT / "data" / "youtube_cookies.txt",
    Path.home() / "Library" / "Application Support" / "ListeningX" / "youtube_cookies.txt",
)
_WHISPER_CLI_CANDIDATES = (
    Path("/Applications/Buzz.app/Contents/Frameworks/buzz/whisper_cpp/whisper-cli"),
    Path("/Applications/Buzz.app/Contents/Resources/buzz/whisper_cpp/whisper-cli"),
)

# English-only (fast path for English workouts / URL import)
MODEL_EN_NAME = "ggml-small.en.bin"
COREML_EN_NAME = "ggml-small.en-encoder.mlmodelc"
MODEL_EN_URLS = (
    "https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-small.en.bin",
    "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en.bin",
)
COREML_EN_ZIP_URLS = (
    "https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-small.en-encoder.mlmodelc.zip",
    "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en-encoder.mlmodelc.zip",
)

# Multilingual (Chinese / Japanese / Korean / Auto-detect)
MODEL_MULTI_NAME = "ggml-small.bin"
COREML_MULTI_NAME = "ggml-small-encoder.mlmodelc"
MODEL_MULTI_URLS = (
    "https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-small.bin",
    "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin",
)
COREML_MULTI_ZIP_URLS = (
    "https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-small-encoder.mlmodelc.zip",
    "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-encoder.mlmodelc.zip",
)

# Keep single-url aliases for older references
MODEL_MULTI_URL = MODEL_MULTI_URLS[0]
COREML_MULTI_ZIP_URL = COREML_MULTI_ZIP_URLS[0]
MODEL_EN_URL = MODEL_EN_URLS[0]
COREML_EN_ZIP_URL = COREML_EN_ZIP_URLS[0]
MODEL_NAME = MODEL_EN_NAME
MODEL_URL = MODEL_EN_URL
COREML_NAME = COREML_EN_NAME
COREML_ZIP_URL = COREML_EN_ZIP_URL
LANGUAGE = "en"  # URL import default; local import defaults to auto

# UI value → whisper --language code (+ whether multilingual weights are required)
_LANGUAGE_OPTIONS: dict[str, dict] = {
    "auto": {"whisper": "auto", "label": "Auto-detect", "multilingual": True},
    "en": {"whisper": "en", "label": "English", "multilingual": False},
    "zh": {"whisper": "zh", "label": "Chinese", "multilingual": True},
    "ja": {"whisper": "ja", "label": "Japanese", "multilingual": True},
    "ko": {"whisper": "ko", "label": "Korean", "multilingual": True},
}
_LANGUAGE_ALIASES = {
    "english": "en",
    "chinese": "zh",
    "japanese": "ja",
    "korean": "ko",
    "auto-detect": "auto",
    "autodetect": "auto",
}

_DOWNLOAD_TIMEOUT_SEC = 60 * 120  # 2h soft cap for very large/slow downloads
_TRANSCRIBE_TIMEOUT_SEC = 60 * 60  # base floor; scaled up for long audio
_EXTRACT_TIMEOUT_SEC = 60 * 10  # base floor for ffmpeg wav extract
_MODEL_DOWNLOAD_TIMEOUT_SEC = 60 * 30
_SRT_STABLE_SEC = 0.6

_jobs_lock = threading.Lock()
_jobs: dict[str, dict] = {}
_cancel_flags: dict[str, threading.Event] = {}
_active_procs: dict[str, subprocess.Popen] = {}
_proc_lock = threading.Lock()


class JobCancelled(Exception):
    pass


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def os_access_exec(path: Path) -> bool:
    try:
        return path.is_file() and (path.stat().st_mode & 0o111) != 0
    except OSError:
        return False


def find_yt_dlp() -> Path | None:
    for cand in _YT_DLP_CANDIDATES:
        if "/" in cand:
            p = Path(cand)
            if os_access_exec(p):
                return p.resolve()
        else:
            which = shutil.which(cand)
            if which:
                return Path(which).resolve()
    return None


def find_cookie_file() -> Path | None:
    for p in _COOKIE_FILE_CANDIDATES:
        try:
            if p.is_file() and p.stat().st_size > 32:
                return p.resolve()
        except OSError:
            continue
    return None


def normalize_cookies_choice(value: str | None) -> str:
    raw = (value or "auto").strip().lower()
    if raw in {"", "auto", "default"}:
        return "auto"
    if raw in {"none", "off", "no"}:
        return "none"
    if raw in {"file", "cookies", "cookies.txt", "txt"}:
        return "file"
    if raw in _COOKIE_BROWSERS:
        return raw
    return "auto"


def load_cookies_pref() -> str:
    try:
        if _COOKIE_PREF_PATH.is_file():
            data = json.loads(_COOKIE_PREF_PATH.read_text(encoding="utf-8"))
            return normalize_cookies_choice(data.get("cookies"))
    except Exception:
        pass
    return "auto"


def save_cookies_pref(choice: str) -> None:
    choice = normalize_cookies_choice(choice)
    try:
        _COOKIE_PREF_PATH.parent.mkdir(parents=True, exist_ok=True)
        _COOKIE_PREF_PATH.write_text(
            json.dumps({"cookies": choice, "updated_at": utc_now_iso()}, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError:
        pass


def _is_youtube_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    return host.endswith("youtube.com") or host in {"youtu.be", "www.youtu.be"}


def _is_bot_block_text(text: str) -> bool:
    low = (text or "").lower()
    return (
        "sign in to confirm" in low
        or "not a bot" in low
        or "cookies-from-browser" in low
        or "use --cookies" in low
    )


def cookie_arg_sets(choice: str | None) -> list[tuple[str, list[str]]]:
    """Return ordered (label, yt-dlp cookie args) attempts."""
    choice = normalize_cookies_choice(choice)
    sets: list[tuple[str, list[str]]] = []
    cookie_file = find_cookie_file()

    def add_browser(name: str) -> None:
        sets.append((f"browser:{name}", ["--cookies-from-browser", name]))

    def add_file() -> None:
        if cookie_file:
            sets.append((f"file:{cookie_file}", ["--cookies", str(cookie_file)]))

    if choice == "none":
        return [("none", [])]

    if choice == "file":
        add_file()
        if not sets:
            raise RuntimeError(
                "未找到 cookies.txt。请导出后放到：\n"
                f"  {_COOKIE_FILE_CANDIDATES[0]}\n"
                f"或 {_COOKIE_FILE_CANDIDATES[1]}"
            )
        return sets

    if choice in _COOKIE_BROWSERS:
        add_browser(choice)
        return sets

    # auto: last preferred browser → cookies.txt → common browsers → none
    pref = load_cookies_pref()
    if pref in _COOKIE_BROWSERS:
        add_browser(pref)
    add_file()
    for name in _COOKIE_BROWSERS:
        if pref == name:
            continue
        add_browser(name)
    sets.append(("none", []))

    seen: set[str] = set()
    out: list[tuple[str, list[str]]] = []
    for label, args in sets:
        if label in seen:
            continue
        seen.add(label)
        out.append((label, args))
    return out


def find_ffmpeg() -> Path | None:
    which = shutil.which("ffmpeg")
    return Path(which).resolve() if which else None


def find_whisper_cli() -> Path | None:
    for p in _WHISPER_CLI_CANDIDATES:
        if os_access_exec(p):
            return p.resolve()
    which = shutil.which("whisper-cli")
    return Path(which).resolve() if which else None


def normalize_language(raw: str | None, *, default: str = "auto") -> str:
    """Normalize UI / API language to: auto | en | zh | ja | ko."""
    v = (raw if raw is not None else default) or default
    v = str(v).strip().lower()
    v = _LANGUAGE_ALIASES.get(v, v)
    if v not in _LANGUAGE_OPTIONS:
        raise ValueError("Unsupported language (use Auto, English, Chinese, Japanese, Korean)")
    return v


def language_label(code: str) -> str:
    opt = _LANGUAGE_OPTIONS.get(code) or _LANGUAGE_OPTIONS["auto"]
    return str(opt["label"])


def whisper_language_code(job_or_lang: dict | str) -> str:
    if isinstance(job_or_lang, dict):
        code = normalize_language(job_or_lang.get("language"), default="en")
    else:
        code = normalize_language(job_or_lang, default="en")
    return str(_LANGUAGE_OPTIONS[code]["whisper"])


def model_spec_for_language(lang_code: str) -> dict:
    """Return ggml + Core ML paths/URLs for the selected language."""
    code = normalize_language(lang_code, default="en")
    multi = bool(_LANGUAGE_OPTIONS[code]["multilingual"])
    if multi:
        return {
            "name": MODEL_MULTI_NAME,
            "urls": MODEL_MULTI_URLS,
            "coreml": COREML_MULTI_NAME,
            "coreml_zip_urls": COREML_MULTI_ZIP_URLS,
            "multilingual": True,
        }
    return {
        "name": MODEL_EN_NAME,
        "urls": MODEL_EN_URLS,
        "coreml": COREML_EN_NAME,
        "coreml_zip_urls": COREML_EN_ZIP_URLS,
        "multilingual": False,
    }


def model_path(lang_code: str | None = None) -> Path:
    if lang_code is None:
        return MODELS_DIR / MODEL_EN_NAME
    return MODELS_DIR / model_spec_for_language(lang_code)["name"]


def coreml_path(lang_code: str | None = None) -> Path:
    if lang_code is None:
        return MODELS_DIR / COREML_EN_NAME
    return MODELS_DIR / model_spec_for_language(lang_code)["coreml"]


def model_ready(lang_code: str | None = None) -> bool:
    code = lang_code or "en"
    ggml = model_path(code)
    return ggml.is_file() and ggml.stat().st_size > 10_000_000


def tool_status() -> dict:
    yt = find_yt_dlp()
    ffmpeg = find_ffmpeg()
    wcli = find_whisper_cli()
    return {
        "yt_dlp": str(yt) if yt else None,
        "ffmpeg": str(ffmpeg) if ffmpeg else None,
        "whisper_cli": str(wcli) if wcli else None,
        "model": MODEL_EN_NAME,
        "model_multilingual": MODEL_MULTI_NAME,
        "language": LANGUAGE,
        "languages": [
            {"id": k, "label": v["label"], "whisper": v["whisper"]}
            for k, v in _LANGUAGE_OPTIONS.items()
        ],
        "model_ready": model_ready("en"),
        "model_ready_multilingual": model_ready("zh"),
        "ready": bool(yt and ffmpeg and wcli),
        "ready_local": bool(ffmpeg and wcli),
        "pipeline": "yt-dlp → ffmpeg wav → whisper-cli → SRT",
        "pipeline_local": "local video/audio → ffmpeg wav → whisper-cli → SRT",
        "pipeline_local_audio": "local audio → ffmpeg 16k wav → whisper-cli → SRT",
        "cookies_default": load_cookies_pref(),
        "cookies_file": str(find_cookie_file()) if find_cookie_file() else None,
        "cookies_browsers": list(_COOKIE_BROWSERS),
    }


_VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".wmv", ".rmvb", ".rm"}
_AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".aac", ".flac", ".ogg"}
_MEDIA_EXTS = _VIDEO_EXTS | _AUDIO_EXTS
_SUPPORTED_LABEL = "MP4, MOV, MKV, AVI, WMV, RMVB, MP3, M4A, WAV, AAC, FLAC"
_SUPPORTED_AUDIO_LABEL = "MP3, M4A, WAV, AAC, FLAC"
# Browser-safe playback: only native MP4 skips video conversion.
_NATIVE_PLAYBACK_EXTS = {".mp4"}
# Audio formats we keep as-is for HTML <audio> (no fake MP4 wrap).
_NATIVE_AUDIO_PLAYBACK_EXTS = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".flac"}


def _ffprobe_duration(path: Path) -> float | None:
    try:
        probe = _run(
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
            timeout=30,
        )
        if probe.returncode == 0:
            return float((probe.stdout or "").strip())
    except Exception:
        pass
    return None


def _assert_media_readable(path: Path, *, kind: str) -> None:
    """Fail fast with a clear message when ffmpeg/ffprobe cannot open the file."""
    dur = _ffprobe_duration(path)
    if dur is not None and math.isfinite(dur):
        return
    # Duration missing is OK for some odd files; try a lightweight ffmpeg probe.
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return
    try:
        proc = _run(
            [
                str(ffmpeg),
                "-hide_banner",
                "-v",
                "error",
                "-i",
                str(path),
                "-f",
                "null",
                "-",
            ],
            timeout=60,
        )
        if proc.returncode == 0:
            return
        err = ((proc.stderr or "") + (proc.stdout or "")).strip()
    except Exception as exc:
        err = str(exc)
    label = "音频" if kind == "audio" else "视频"
    raise RuntimeError(f"无法读取这个{label}文件")


def probe_video(path: Path) -> dict:
    """Return name/size/duration for a local video or audio file."""
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    ext = path.suffix.lower()
    if ext not in _MEDIA_EXTS:
        raise ValueError(f"Unsupported format (supported: {_SUPPORTED_LABEL})")
    kind = "audio" if ext in _AUDIO_EXTS else "video"
    size = path.stat().st_size
    duration = _ffprobe_duration(path)
    if kind == "audio":
        needs_convert = False
    else:
        needs_convert = ext not in _NATIVE_PLAYBACK_EXTS
    return {
        "path": str(path),
        "name": path.name,
        "size_bytes": size,
        "size_mb": round(size / (1024 * 1024), 1),
        "duration_sec": round(duration, 1) if duration else None,
        "duration_label": _fmt_duration(duration) if duration else "—",
        "ext": ext,
        "media_kind": kind,
        "needs_convert": needs_convert,
    }


def _fmt_duration(seconds: float | None) -> str:
    if seconds is None or not math.isfinite(seconds):
        return "—"
    total = max(0, int(seconds))
    m, s = divmod(total, 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return f"{h}h {m}m"
    return f"{m} min {s:02d}s" if m else f"{s}s"


def pick_local_video() -> dict:
    """Open macOS Finder file picker; return probe result for video or audio."""
    script = (
        'POSIX path of (choose file with prompt '
        '"Select a video or audio file for Listening Ripper X")'
    )
    try:
        proc = _run(["osascript", "-e", script], timeout=300)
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
    return probe_video(Path(raw))


def validate_local_video_path(path: str) -> Path:
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise ValueError(f"找不到媒体文件：{path}")
    ext = p.suffix.lower()
    if ext not in _MEDIA_EXTS:
        raise ValueError(
            f"文件类型不支持（当前后缀 {p.suffix!r}）。支持：{_SUPPORTED_LABEL}"
        )
    if "\x00" in str(p):
        raise ValueError("Invalid path")
    return p


def validate_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        raise ValueError("Please paste a video URL")
    if len(raw) > 2000:
        raise ValueError("URL is too long")
    if any(ch.isspace() for ch in raw):
        raise ValueError("URL must not contain spaces or line breaks")
    if not _URL_RE.match(raw):
        raise ValueError("Unsupported URL (must start with http:// or https://)")
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Unsupported URL")
    # Passed to yt-dlp as argv (not via shell). Allow normal query chars like &t=12s.
    if any(c in raw for c in ("`", "\n", "\r", "\x00")):
        raise ValueError("Unsupported URL")
    return raw


def _job_dir(job_id: str) -> Path:
    return PROCESSING_DIR / job_id


def _write_job(job: dict) -> None:
    job["updated_at"] = utc_now_iso()
    path = _job_dir(job["job_id"]) / "job.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(job, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with _jobs_lock:
        _jobs[job["job_id"]] = dict(job)


def get_job(job_id: str) -> dict | None:
    with _jobs_lock:
        if job_id in _jobs:
            return dict(_jobs[job_id])
    path = _job_dir(job_id) / "job.json"
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            with _jobs_lock:
                _jobs[job_id] = data
            return dict(data)
        except (json.JSONDecodeError, OSError):
            return None
    return None


def _set_status(job: dict, status: str, message: str, **extra) -> None:
    job["status"] = status
    job["message"] = message
    for k, v in extra.items():
        job[k] = v
    _write_job(job)


def _fmt_elapsed(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


def _wav_duration_sec(wav: Path) -> float | None:
    """Estimate duration for 16 kHz mono s16le WAV (our ffmpeg extract format)."""
    try:
        size = Path(wav).stat().st_size
    except OSError:
        return None
    if size <= 44:
        return None
    return max(0.0, (size - 44) / 32000.0)


def _extract_timeout_sec(video: Path) -> int:
    """ffmpeg audio extract: scale with file size; floor 10m, cap 45m — not infinite."""
    try:
        mb = Path(video).stat().st_size / (1024 * 1024)
    except OSError:
        mb = 0
    return int(min(45 * 60, max(_EXTRACT_TIMEOUT_SEC, mb * 6 + 180)))


def _transcribe_timeout_sec(wav: Path) -> int:
    """whisper-cli: ~3× realtime + buffer; floor 90m, cap 4h for long interviews."""
    dur = _wav_duration_sec(wav) or 0.0
    return int(min(4 * 3600, max(90 * 60, dur * 3.0 + 600)))


def _parse_ytdlp_percent(line: str) -> int | None:
    """Parse real yt-dlp download percent. Ignore fragment/unknown lines without %."""
    if "[download]" not in line:
        return None
    # Prefer "of ~" / "of " size lines; skip destination-only lines
    m = re.search(r"\[download\]\s+(\d{1,3}(?:\.\d+)?)%", line)
    if not m:
        return None
    return min(100, int(float(m.group(1))))


def _check_cancelled(job_id: str) -> None:
    flag = _cancel_flags.get(job_id)
    if flag and flag.is_set():
        raise JobCancelled("Cancelled")


def _kill_proc(proc: subprocess.Popen | None) -> None:
    """Terminate process and its process group (ffmpeg / whisper-cli children)."""
    if not proc:
        return
    if proc.poll() is not None:
        for stream in (proc.stdout, proc.stderr):
            try:
                if stream:
                    stream.close()
            except OSError:
                pass
        return
    pid = proc.pid
    try:
        os.killpg(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.terminate()
        except OSError:
            pass
    try:
        proc.wait(timeout=6)
    except (subprocess.TimeoutExpired, OSError):
        try:
            os.killpg(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=3)
        except (subprocess.TimeoutExpired, OSError):
            pass
    for stream in (proc.stdout, proc.stderr):
        try:
            if stream:
                stream.close()
        except OSError:
            pass


def cancel_job(job_id: str) -> dict | None:
    job = get_job(job_id)
    if not job:
        return None
    if job.get("status") in {"ready", "error", "cancelled"}:
        return job
    _cancel_flags.setdefault(job_id, threading.Event()).set()
    with _proc_lock:
        proc = _active_procs.pop(job_id, None)
    print(f"[CANCEL] job={job_id} killing pid={getattr(proc, 'pid', None)}", flush=True)
    _kill_proc(proc)
    try:
        job_path = str(_job_dir(job_id))
        subprocess.run(
            ["pkill", "-TERM", "-f", job_path],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        time.sleep(0.4)
        subprocess.run(
            ["pkill", "-KILL", "-f", job_path],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass
    job = get_job(job_id) or job
    _set_status(job, "cancelled", "Cancelled", error="Cancelled")
    return get_job(job_id)


def _run(cmd: list[str], *, cwd: Path | None = None, timeout: int | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        check=False,
    )


def _popen(
    job_id: str,
    cmd: list[str],
    *,
    cwd: Path | None = None,
    text: bool = True,
) -> subprocess.Popen:
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=text,
        shell=False,
        start_new_session=True,
    )
    with _proc_lock:
        _active_procs[job_id] = proc
    return proc


def _decode_pipe_bytes(data: bytes) -> str:
    """Decode whisper/ffmpeg pipe bytes; never raise on invalid UTF-8."""
    return data.decode("utf-8", errors="replace")


def _read_srt_text(path: Path) -> str:
    """Read an SRT file tolerating invalid UTF-8 from whisper-cli Chinese output."""
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return raw.decode("utf-8", errors="replace")


def _error_detail_from_logs(
    exit_code: int | None,
    stderr_lines: list[str],
    stdout_lines: list[str],
    *,
    fallback: str,
) -> str:
    """Build a failure message that prefers exit code over progress spam."""
    parts: list[str] = []
    if exit_code is not None:
        parts.append(f"exit code {exit_code}")
    # Drop progress callback lines — they are not the failure reason.
    useful = [
        ln
        for ln in stderr_lines
        if ln.strip()
        and "whisper_print_progress_callback" not in ln
        and "progress =" not in ln
    ]
    tail = _tail_text(useful) if useful else ""
    if not tail:
        # stdout may contain transcript; keep very short and avoid if empty
        tail = ""
    if tail:
        parts.append(tail)
    if not parts:
        parts.append(fallback)
    return " — ".join(parts)


def _clear_proc(job_id: str) -> None:
    with _proc_lock:
        _active_procs.pop(job_id, None)


def _fetch_title(yt_dlp: Path, url: str, *, cookie_args: list[str] | None = None) -> str | None:
    try:
        cmd = [str(yt_dlp), "--no-playlist", "--print", "%(title)s", "--skip-download"]
        if cookie_args:
            cmd.extend(cookie_args)
        cmd.append(url)
        proc = _run(cmd, timeout=90)
        if proc.returncode == 0:
            return (proc.stdout or "").strip().splitlines()[0].strip() or None
    except (subprocess.TimeoutExpired, OSError, IndexError):
        pass
    return None


def _remember_cookie_success(label: str) -> None:
    if label.startswith("browser:"):
        save_cookies_pref(label.split(":", 1)[1])
    elif label.startswith("file:"):
        save_cookies_pref("file")


def _download_file(job: dict, url: str, dest: Path, *, label: str) -> None:
    tmp = Path(str(dest) + ".partial")
    if tmp.exists():
        try:
            tmp.unlink()
        except OSError:
            pass
    started = time.time()
    with urllib.request.urlopen(url, timeout=300) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        with tmp.open("wb") as out:
            while True:
                _check_cancelled(job["job_id"])
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                elapsed = time.time() - started
                if total > 0:
                    pct = min(99, int(done * 100 / total))
                    _set_status(
                        job,
                        "downloading_model",
                        f"{label} {pct}%",
                        progress_percent=pct,
                        elapsed_sec=int(elapsed),
                    )
                else:
                    _set_status(
                        job,
                        "downloading_model",
                        f"{label} {_fmt_elapsed(elapsed)}",
                        elapsed_sec=int(elapsed),
                    )
                if elapsed > _MODEL_DOWNLOAD_TIMEOUT_SEC:
                    raise RuntimeError("转录模型下载超时")
    tmp.replace(dest)


def ensure_model(job: dict) -> Path:
    """Download the ggml (+ optional Core ML encoder) needed for this job's language."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    lang = normalize_language(job.get("language"), default="en")
    spec = model_spec_for_language(lang)
    ggml = MODELS_DIR / spec["name"]
    coreml = MODELS_DIR / spec["coreml"]

    job["model"] = spec["name"]
    job["model_multilingual"] = spec["multilingual"]
    _write_job(job)

    if not (ggml.is_file() and ggml.stat().st_size > 10_000_000):
        _set_status(
            job,
            "downloading_model",
            f"正在下载转录模型（{spec['name']}）… 0%",
            progress_percent=0,
        )
        last_err: Exception | None = None
        for url in spec["urls"]:
            try:
                _download_file(
                    job,
                    url,
                    ggml,
                    label=f"正在下载转录模型（{spec['name']}）…",
                )
                last_err = None
                break
            except JobCancelled:
                raise
            except Exception as exc:
                last_err = exc
                print(f"[MODEL] download failed from {url}: {exc}", flush=True)
        if last_err is not None:
            raise RuntimeError(f"Model download failed: {last_err}") from last_err

    if not coreml.is_dir():
        # Buzz whisper-cli prefers a sibling Core ML encoder; download when missing.
        zip_path = MODELS_DIR / f"{spec['coreml']}.zip"
        _set_status(
            job,
            "downloading_model",
            "正在下载转录模型（Core ML）… 0%",
            progress_percent=0,
        )
        for url in spec["coreml_zip_urls"]:
            try:
                _download_file(
                    job,
                    url,
                    zip_path,
                    label="正在下载转录模型（Core ML）…",
                )
                with zipfile.ZipFile(zip_path, "r") as zf:
                    zf.extractall(MODELS_DIR)
                try:
                    zip_path.unlink()
                except OSError:
                    pass
                break
            except JobCancelled:
                raise
            except Exception as exc:
                print(f"[MODEL] Core ML download skipped/failed ({url}): {exc}", flush=True)

    if not (ggml.is_file() and ggml.stat().st_size > 10_000_000):
        raise RuntimeError(f"Transcription model not ready: {spec['name']}")
    print(f"[MODEL] using {ggml.name} for language={lang}", flush=True)
    return ggml


def _download_resolved_audio(job: dict, audio_url: str, out_dir: Path) -> Path:
    """Download a direct public audio file (mp3/m4a/…)."""
    from urllib.parse import urlparse

    _set_status(job, "downloading", "正在下载音频…", progress_percent=None)
    _check_cancelled(job["job_id"])
    path = urlparse(audio_url).path.lower()
    ext = ".mp3"
    for candidate in (".mp3", ".m4a", ".wav", ".ogg", ".aac", ".flac"):
        if path.endswith(candidate):
            ext = candidate
            break
    dest = out_dir / f"audio{ext}"
    started = time.time()
    try:
        download_audio_file(audio_url, dest, timeout=_DOWNLOAD_TIMEOUT_SEC)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"音频下载失败: {exc}") from exc
    elapsed = time.time() - started
    if not dest.is_file() or dest.stat().st_size < 1000:
        raise RuntimeError("音频下载失败（文件缺失）")
    _set_status(
        job,
        "downloading",
        f"正在下载音频… 完成（{_fmt_elapsed(elapsed)}）",
        elapsed_sec=int(elapsed),
        progress_percent=100,
    )
    return dest.resolve()


def _acquire_url_media(job: dict, yt_dlp: Path, url: str, out_dir: Path) -> tuple[Path, str]:
    """Return (media_path, media_kind). Prefer BBC/direct-audio without touching yt-dlp params."""
    if should_try_audio_page(url):
        if is_bbc_sounds_live_url(url):
            raise RuntimeError("BBC 直播电台链接暂不支持，请使用单集播客页面（非 /live/）")
        if is_bbc_audio_play_url(url) or is_bbc_programmes_episode_url(url):
            reading_msg = "正在解析 BBC 播客音频…"
        elif is_bbc_learning_english_url(url):
            reading_msg = "正在读取 BBC 页面…"
        else:
            reading_msg = "正在识别音频链接…"
        _set_status(job, "downloading", reading_msg, progress_percent=None)
        _check_cancelled(job["job_id"])
        resolve_error: Exception | None = None
        resolved = None
        try:
            resolved = resolve_audio_source(url)
        except Exception as exc:  # noqa: BLE001
            resolve_error = exc
            print(f"[AUDIO_URL] resolve failed: {exc}", flush=True)
        if resolved:
            audio_url = resolved["audio_url"]
            if resolved.get("title") and not job.get("title"):
                job["title"] = resolved["title"]
                _write_job(job)
            _set_status(
                job,
                "downloading",
                f"找到音频… {audio_url.rsplit('/', 1)[-1][:60]}",
                progress_percent=None,
            )
            media = _download_resolved_audio(job, audio_url, out_dir)
            job["media_kind"] = "audio"
            job["audio_source"] = resolved.get("source")
            job["audio_url"] = audio_url
            if resolved.get("episode_pid"):
                job["bbc_episode_pid"] = resolved["episode_pid"]
            if resolved.get("vpid"):
                job["bbc_vpid"] = resolved["vpid"]
            _write_job(job)
            return media, "audio"
        # Direct .mp3/.m4a/… must resolve.
        if is_direct_audio_url(url):
            raise RuntimeError(str(resolve_error) if resolve_error else "未找到可下载音频")
        # BBC Sounds / programmes: yt-dlp usually cannot extract playlist — fail clearly.
        if is_bbc_audio_play_url(url) or is_bbc_programmes_episode_url(url):
            raise RuntimeError(
                str(resolve_error)
                if resolve_error
                else "无法从 BBC 播客页面提取公开音频"
            )
        # BBC Learning English pages vary:
        # some expose public MP3 (LEFTN), others are embedded video only (EIAM)
        # where yt-dlp works — fall through instead of hard-failing.
        if is_bbc_learning_english_url(url):
            print(
                f"[AUDIO_URL] no public MP3 on BBC page; falling back to yt-dlp ({resolve_error})",
                flush=True,
            )
            _set_status(
                job,
                "downloading",
                "未找到公开 MP3，改用视频下载…",
                progress_percent=None,
            )

    # Default: YouTube / video yt-dlp path (with optional browser cookies for bot checks)
    cookie_choice = normalize_cookies_choice(job.get("cookies"))
    attempts = cookie_arg_sets(cookie_choice)
    # For non-YouTube, try without cookies first unless user forced a source.
    if not _is_youtube_url(url) and cookie_choice == "auto":
        attempts = [("none", [])] + [a for a in attempts if a[0] != "none"]

    if not job.get("title"):
        for label, cargs in attempts:
            title = _fetch_title(yt_dlp, url, cookie_args=cargs)
            if title:
                job["title"] = title
                job["cookies_used"] = label
                _remember_cookie_success(label)
                _write_job(job)
                break

    last_err: Exception | None = None
    video: Path | None = None
    for label, cargs in attempts:
        try:
            print(f"[DOWNLOAD] trying cookies={label}", flush=True)
            job["cookies_used"] = label
            _write_job(job)
            video = _download_video_once(job, yt_dlp, url, out_dir, cookie_args=cargs)
            _remember_cookie_success(label)
            last_err = None
            break
        except JobCancelled:
            raise
        except Exception as exc:
            last_err = exc
            msg = str(exc)
            print(f"[DOWNLOAD] cookies={label} failed: {msg}", flush=True)
            low = msg.lower()
            retryable = (
                _is_bot_block_text(msg)
                or "could not find" in low
                or "operation not permitted" in low
                or "failed to decrypt" in low
                or "cookies" in low
            )
            if retryable:
                continue
            break
    if video is None:
        err = str(last_err or "Video download failed")
        if _is_bot_block_text(err) or _is_youtube_url(url):
            raise RuntimeError(
                "YouTube 需要登录验证（bot check）。请在 Import URL 选择 Chrome Cookie，"
                "并确保 Chrome 已登录 YouTube；或导出 cookies.txt 到 "
                f"{_COOKIE_FILE_CANDIDATES[0]}"
            ) from last_err
        raise RuntimeError(err) from last_err

    kind = "audio" if video.suffix.lower() in {".mp3", ".m4a", ".wav", ".ogg", ".aac"} else "video"
    # Existing wrap keeps browser playback for rare audio via yt-dlp; BBC path skips wrap.
    if kind == "audio":
        job["media_kind"] = "audio"
    else:
        job["media_kind"] = "video"
    _write_job(job)
    return video, job["media_kind"]


def _download_video_once(
    job: dict,
    yt_dlp: Path,
    url: str,
    out_dir: Path,
    *,
    cookie_args: list[str] | None = None,
) -> Path:
    _set_status(job, "downloading", "正在下载视频…", progress_percent=None)
    _check_cancelled(job["job_id"])
    # Cap at 720p + prefer H.264 (avc1). AV1/mp4 often blacks out in Safari.
    # Listening practice does not need 1440p/2160p.
    cmd = [
        str(yt_dlp),
        "--no-playlist",
        "--no-mtime",
        "--newline",
        "-f",
        (
            "bv*[height<=720][ext=mp4][vcodec^=avc1]+ba[ext=m4a]/"
            "bv*[height<=720][vcodec^=avc1]+ba/"
            "b[height<=720][ext=mp4][vcodec^=avc1]/"
            "bv*[height<=720][ext=mp4]+ba[ext=m4a]/"
            "b[height<=720][ext=mp4]/"
            "bv*[height<=720]+ba/"
            "best[height<=720]/"
            "best"
        ),
        "--merge-output-format",
        "mp4",
        "-o",
        str(out_dir / "video.%(ext)s"),
    ]
    if cookie_args:
        cmd.extend(cookie_args)
    cmd.append(url)
    proc: subprocess.Popen | None = None
    stdout_lines: list[str] = []
    stderr_lines: list[str] = []
    progress_state: dict[str, int | None] = {"pct": None}
    pct_lock = threading.Lock()

    def _drain(stream: object | None, bucket: list[str], *, parse_pct: bool) -> None:
        if stream is None:
            return
        try:
            while True:
                line = stream.readline()  # type: ignore[attr-defined]
                if not line:
                    break
                text = line if isinstance(line, str) else _decode_pipe_bytes(line)
                bucket.append(text)
                if parse_pct:
                    pct = _parse_ytdlp_percent(text)
                    if pct is not None:
                        with pct_lock:
                            prev = progress_state["pct"]
                            if prev is None or pct >= prev or pct == 100:
                                progress_state["pct"] = pct
        except Exception as exc:  # noqa: BLE001
            print(f"[DOWNLOAD] drain error (continuing): {exc}", flush=True)

    try:
        proc = _popen(job["job_id"], cmd, cwd=out_dir)
        t_out = threading.Thread(
            target=_drain, args=(proc.stdout, stdout_lines), kwargs={"parse_pct": True}, daemon=True
        )
        t_err = threading.Thread(
            target=_drain, args=(proc.stderr, stderr_lines), kwargs={"parse_pct": False}, daemon=True
        )
        t_out.start()
        t_err.start()
        started = time.time()
        while proc.poll() is None:
            _check_cancelled(job["job_id"])
            elapsed = time.time() - started
            if elapsed > _DOWNLOAD_TIMEOUT_SEC:
                raise RuntimeError(
                    f"Video download timed out after {_fmt_elapsed(_DOWNLOAD_TIMEOUT_SEC)} "
                    "(long videos need a stable network; please retry)"
                )
            with pct_lock:
                pct_now = progress_state["pct"]
            if pct_now is not None:
                msg = f"正在下载视频… {pct_now}% · 已用 {_fmt_elapsed(elapsed)}"
            else:
                msg = f"正在下载视频… 已用 {_fmt_elapsed(elapsed)}"
            _set_status(
                job,
                "downloading",
                msg,
                elapsed_sec=int(elapsed),
                progress_percent=pct_now,
            )
            time.sleep(1.0)
        t_out.join(timeout=3)
        t_err.join(timeout=3)
        stdout = "".join(stdout_lines)
        stderr = "".join(stderr_lines)
    except JobCancelled:
        _kill_proc(proc)
        raise
    except Exception as exc:
        _kill_proc(proc)
        raise RuntimeError(f"Video download failed: {exc}") from exc
    finally:
        _clear_proc(job["job_id"])

    if not proc or proc.returncode != 0:
        combined = stderr + stdout
        low = combined.lower()
        if "unsupported url" in low or "no video" in low:
            raise RuntimeError("Unsupported URL")
        if _is_bot_block_text(combined):
            raise RuntimeError(
                "Sign in to confirm you’re not a bot (need browser cookies)"
            )
        # Keep a short stderr hint for debugging
        hint = ""
        for line in combined.splitlines():
            if "ERROR:" in line:
                hint = line.strip()
                break
        if hint:
            raise RuntimeError(f"Video download failed: {hint[:220]}")
        raise RuntimeError("Video download failed")

    video = (out_dir / "video.mp4").resolve()
    if not video.is_file():
        cands = [
            p.resolve()
            for p in out_dir.glob("video.*")
            if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".mp3", ".m4a", ".wav", ".ogg", ".aac"}
        ]
        if not cands:
            raise RuntimeError("Video download failed (file missing)")
        video = cands[0]
    # Audio-only sources (VOA/BNE MP3): wrap into MP4 so the player can open it
    if video.suffix.lower() in {".mp3", ".m4a", ".wav", ".ogg", ".aac"}:
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found (needed for audio URL → MP4)")
        wrapped = (out_dir / "video.mp4").resolve()
        _set_status(job, "downloading", "正在把音频封装为可播放视频…", progress_percent=100)
        try:
            _run(
                [
                    str(ffmpeg),
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=black:s=1280x720:r=1",
                    "-i",
                    str(video),
                    "-shortest",
                    "-c:v",
                    "libx264",
                    "-tune",
                    "stillimage",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    str(wrapped),
                ],
                cwd=out_dir,
                timeout=600,
            )
        except Exception as exc:
            raise RuntimeError(f"Audio wrap failed: {exc}") from exc
        if not wrapped.is_file():
            raise RuntimeError("Audio wrap failed (mp4 missing)")
        video = wrapped
    _set_status(job, "downloading", "正在下载视频… 完成", progress_percent=100)
    return video


def _download_video(job: dict, yt_dlp: Path, url: str, out_dir: Path) -> Path:
    """Back-compat wrapper — prefer cookie retry path in _acquire_url_media."""
    return _download_video_once(job, yt_dlp, url, out_dir)


def _extract_wav(job: dict, ffmpeg: Path, video: Path, out_dir: Path) -> tuple[Path, float]:
    video = Path(video).resolve()
    out_dir = Path(out_dir).resolve()
    wav = out_dir / "audio.wav"
    _set_status(job, "extracting", "正在处理音频…", progress_percent=None)
    _check_cancelled(job["job_id"])
    if not video.is_file():
        raise RuntimeError("Audio extract failed (video missing)")
    t0 = time.time()
    extract_timeout = _extract_timeout_sec(video)
    try:
        proc = _run(
            [
                str(ffmpeg),
                "-y",
                "-i",
                str(video),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "pcm_s16le",
                str(wav),
            ],
            cwd=out_dir,
            timeout=extract_timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"Audio extract timed out after {_fmt_elapsed(extract_timeout)} "
            "(long video; please retry)"
        ) from exc
    elapsed = time.time() - t0
    if proc.returncode != 0 or not wav.is_file():
        err = ((proc.stderr or "") + (proc.stdout or "")).strip()
        detail = err.splitlines()[-1] if err else f"code {proc.returncode}"
        try:
            (out_dir / "ffmpeg.extract.log").write_text(err[:8000], encoding="utf-8", errors="replace")
        except OSError:
            pass
        # Prefer a clear Chinese message for local audio / bad media.
        raise RuntimeError(f"无法读取这个音频文件（{detail}）")
    job["extract_sec"] = round(elapsed, 2)
    _set_status(
        job,
        "extracting",
        f"正在处理音频… 完成（{_fmt_elapsed(elapsed)}）",
        extract_sec=job["extract_sec"],
        progress_percent=None,
    )
    return wav, elapsed


def _parse_progress(line: str) -> int | None:
    m = re.search(r"(\d{1,3})\s*%", line)
    if m:
        return min(100, int(m.group(1)))
    return None


def _tail_text(chunks: list[str], *, max_chars: int = 400) -> str:
    text = "".join(chunks).strip()
    if len(text) <= max_chars:
        return text
    return text[-max_chars:]


def _transcribe(job: dict, wcli: Path, model: Path, wav: Path, out_dir: Path) -> tuple[Path, float]:
    """Run whisper-cli transcription (never translation).

    Language comes from job['language'] (auto|en|zh|ja|ko) and is passed to --language.
    Designed to be shared by Local and URL import paths.
    """
    out_dir = Path(out_dir).resolve()
    wav = Path(wav).resolve()
    for old in out_dir.glob("*.srt"):
        try:
            old.unlink()
        except OSError:
            pass
    for old_name in ("subtitle.json", "words.json"):
        old = out_dir / old_name
        try:
            if old.is_file():
                old.unlink()
        except OSError:
            pass

    lang_ui = normalize_language(job.get("language"), default="en")
    lang_whisper = whisper_language_code(lang_ui)

    print("[TRANSCRIBE] started", flush=True)
    print(f"[TRANSCRIBE] language = {lang_whisper}", flush=True)
    _set_status(
        job,
        "transcribing",
        f"正在生成字幕，请稍候…（语言：{language_label(lang_ui)}）",
        progress_percent=None,
    )
    phase_started = time.time()
    out_prefix = out_dir / "subtitle"
    # Cap threads — too many (e.g. 17) can stall Metal/CoreML on long files.
    threads = max(2, min(8, (os.cpu_count() or 4) - 1))
    cmd = [
        str(wcli),
        "--model",
        str(Path(model).resolve()),
        "--file",
        str(wav),
        "--language",
        lang_whisper,
        # Explicit transcription (NOT --translate)
        "--output-srt",
        # Full JSON includes per-token offsets → word-level karaoke timings
        "--output-json-full",
        "--output-file",
        str(out_prefix),
        "--print-progress",
        "--threads",
        str(threads),
    ]
    # Log args without dumping full absolute paths of user media
    safe_args = []
    skip_next = False
    for i, a in enumerate(cmd):
        if skip_next:
            skip_next = False
            continue
        if a in ("--file",):
            safe_args.extend([a, Path(cmd[i + 1]).name])
            skip_next = True
        elif a in ("--model", "--output-file"):
            safe_args.extend([a, Path(cmd[i + 1]).name])
            skip_next = True
        elif a == str(wcli):
            safe_args.append("whisper-cli")
        else:
            safe_args.append(a)
    print(f"[TRANSCRIBE] whisper-cli args: {' '.join(safe_args)}", flush=True)

    # Binary pipes: Chinese whisper output can contain invalid UTF-8; text=True
    # raised UnicodeDecodeError, closed the pipe, and killed whisper with SIGPIPE (-13).
    proc = _popen(job["job_id"], cmd, cwd=out_dir, text=False)
    print(f"[TRANSCRIBE] process pid: {proc.pid}", flush=True)

    stdout_lines: list[str] = []
    stderr_lines: list[str] = []
    progress_state: dict[str, int | None] = {"pct": None}
    pct_lock = threading.Lock()

    def _drain(stream: object | None, bucket: list[str], *, parse_pct: bool) -> None:
        if stream is None:
            return
        try:
            while True:
                raw = stream.readline()  # type: ignore[attr-defined]
                if not raw:
                    break
                if isinstance(raw, bytes):
                    line = _decode_pipe_bytes(raw)
                else:
                    line = str(raw)
                bucket.append(line)
                if parse_pct:
                    pct = _parse_progress(line)
                    if pct is not None:
                        with pct_lock:
                            prev = progress_state["pct"]
                            if prev is None or pct >= prev or pct == 100:
                                progress_state["pct"] = pct
                                print(f"[TRANSCRIBE] progress: {pct}%", flush=True)
        except Exception as exc:  # noqa: BLE001
            # Keep the pipe open — closing mid-run causes SIGPIPE in whisper-cli.
            print(f"[TRANSCRIBE] drain error (continuing): {exc}", flush=True)
            try:
                while True:
                    raw = stream.read(4096)  # type: ignore[attr-defined]
                    if not raw:
                        break
                    if isinstance(raw, bytes):
                        bucket.append(_decode_pipe_bytes(raw))
                    else:
                        bucket.append(str(raw))
            except Exception as exc2:  # noqa: BLE001
                print(f"[TRANSCRIBE] drain fallback error: {exc2}", flush=True)
        # Do not close stdout/stderr here; parent owns the process lifetime.

    # CRITICAL: drain BOTH pipes. Reading only stderr filled stdout and hung whisper ~91%.
    t_out = threading.Thread(
        target=_drain, args=(proc.stdout, stdout_lines), kwargs={"parse_pct": False}, daemon=True
    )
    t_err = threading.Thread(
        target=_drain, args=(proc.stderr, stderr_lines), kwargs={"parse_pct": True}, daemon=True
    )
    t_out.start()
    t_err.start()

    deadline = time.time() + _transcribe_timeout_sec(wav)
    exit_code: int | None = None
    timed_out = False

    try:
        while time.time() < deadline:
            _check_cancelled(job["job_id"])

            elapsed = time.time() - phase_started
            with pct_lock:
                pct_now = progress_state["pct"]
            if pct_now is not None:
                msg = f"正在生成字幕… {pct_now}% · 已用 {_fmt_elapsed(elapsed)}"
            else:
                msg = f"正在生成字幕，请稍候… · 已用 {_fmt_elapsed(elapsed)}"
            _set_status(
                job,
                "transcribing",
                msg,
                elapsed_sec=int(elapsed),
                progress_percent=pct_now,
                phase_elapsed_sec=int(elapsed),
            )

            code = proc.poll()
            if code is not None:
                exit_code = code
                t_out.join(timeout=3)
                t_err.join(timeout=3)
                print("[TRANSCRIBE] process exited", flush=True)
                print(f"[TRANSCRIBE] exit code: {code}", flush=True)
                time.sleep(0.25)
                break

            time.sleep(0.4)
        else:
            timed_out = True
            print("[TRANSCRIBE] timeout — killing process", flush=True)
            _kill_proc(proc)
            raise RuntimeError("Transcription failed: timed out waiting for whisper-cli")
    except JobCancelled:
        print("[TRANSCRIBE] cancelled — killing process", flush=True)
        _kill_proc(proc)
        raise
    finally:
        if proc.poll() is None:
            _kill_proc(proc)
        t_out.join(timeout=1)
        t_err.join(timeout=1)
        _clear_proc(job["job_id"])

    if timed_out:
        raise RuntimeError("Transcription failed: timed out waiting for whisper-cli")

    if exit_code is None:
        exit_code = proc.poll()

    elapsed = time.time() - phase_started
    srts = sorted(out_dir.glob("*.srt"), key=lambda p: p.stat().st_mtime, reverse=True)
    srt_path = srts[0] if srts else None
    srt_size = srt_path.stat().st_size if srt_path and srt_path.is_file() else 0

    try:
        (out_dir / "whisper.stdout.log").write_text(
            "".join(stdout_lines), encoding="utf-8", errors="replace"
        )
        (out_dir / "whisper.stderr.log").write_text(
            "".join(stderr_lines), encoding="utf-8", errors="replace"
        )
    except OSError:
        pass

    # Capture auto-detect result for lesson language tagging (subtitle.zh.srt etc.).
    detected = None
    blob = "".join(stderr_lines)
    m_det = re.search(r"auto-detected language:\s*([a-z]{2})\b", blob, re.I)
    if m_det:
        detected = m_det.group(1).lower()
    elif lang_whisper and lang_whisper != "auto":
        detected = lang_whisper
    if detected:
        job["detected_language"] = detected
        print(f"[TRANSCRIBE] detected_language = {detected}", flush=True)

    print(f"[TRANSCRIBE] exit code: {exit_code}", flush=True)

    if exit_code not in (0, None):
        detail = _error_detail_from_logs(
            exit_code, stderr_lines, stdout_lines, fallback="whisper-cli failed"
        )
        print(f"[TRANSCRIBE] failed: {detail}", flush=True)
        raise RuntimeError(f"Transcription failed: {detail}")

    if srt_path is None or not srt_path.is_file():
        # Fallback: whisper sometimes uses a slightly different name
        for cand in (out_dir / "subtitle.srt", out_prefix.with_suffix(".srt")):
            if cand.is_file():
                srt_path = cand
                srt_size = cand.stat().st_size
                break

    if srt_path is None or not srt_path.is_file():
        detail = _error_detail_from_logs(
            exit_code,
            stderr_lines,
            stdout_lines,
            fallback="SRT file missing after whisper-cli exit",
        )
        print(f"[TRANSCRIBE] failed: {detail}", flush=True)
        raise RuntimeError(f"Transcription failed: {detail}")

    # Empty SRT is allowed (e.g. silence) when whisper exited cleanly and wrote the file.
    srt_size = srt_path.stat().st_size
    print(f"[TRANSCRIBE] SRT generated: {srt_path}", flush=True)
    print(f"[TRANSCRIBE] SRT size: {srt_size}", flush=True)
    print(f"[TRANSCRIBE] exit code: {exit_code}", flush=True)

    # Best-effort word timings from --output-json-full (does not fail the job).
    try:
        from .word_timing import build_words_json_from_whisper_dir

        words_path = build_words_json_from_whisper_dir(out_dir)
        if words_path:
            job["words_path"] = str(words_path)
            print(f"[TRANSCRIBE] words.json: {words_path}", flush=True)
        else:
            print("[TRANSCRIBE] words.json: not produced (no token timings)", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[TRANSCRIBE] words.json skipped: {exc}", flush=True)

    job["transcribe_sec"] = round(elapsed, 2)
    job["whisper_exit_code"] = exit_code
    return srt_path, elapsed


def _normalize_srt(srt: Path, out_dir: Path) -> Path:
    dest = out_dir / "subtitle.srt"
    # Rewrite with UTF-8 replace so downstream readers never hit invalid bytes.
    text = _read_srt_text(srt)
    dest.write_text(text, encoding="utf-8")
    return dest


def _count_cues(srt: Path) -> int:
    try:
        return len(re.findall(r"-->", _read_srt_text(srt)))
    except OSError:
        return 0


def _wait_proc(job_id: str, proc: subprocess.Popen, *, status: str, message: str) -> tuple[int, str]:
    """Wait for a subprocess; return (returncode, stderr+stdout)."""
    stderr_chunks: list[str] = []
    stdout_chunks: list[str] = []
    started = time.time()
    try:
        while proc.poll() is None:
            _check_cancelled(job_id)
            # Drain pipes so ffmpeg cannot block on full buffers
            if proc.stderr:
                r, _, _ = select.select([proc.stderr], [], [], 0.2)
                if r:
                    chunk = proc.stderr.read(4096)
                    if chunk:
                        stderr_chunks.append(chunk)
            if proc.stdout:
                r, _, _ = select.select([proc.stdout], [], [], 0)
                if r:
                    chunk = proc.stdout.read(4096)
                    if chunk:
                        stdout_chunks.append(chunk)
            elapsed = time.time() - started
            job = get_job(job_id)
            if job:
                _set_status(
                    job,
                    status,
                    f"{message} {_fmt_elapsed(elapsed)} elapsed",
                    elapsed_sec=int(elapsed),
                )
            time.sleep(0.15)
        out, err = proc.communicate(timeout=5)
        if out:
            stdout_chunks.append(out)
        if err:
            stderr_chunks.append(err)
    except JobCancelled:
        _kill_proc(proc)
        raise
    finally:
        if proc.poll() is None:
            _kill_proc(proc)
        _clear_proc(job_id)
    return proc.returncode or 0, "".join(stderr_chunks) + "\n" + "".join(stdout_chunks)


def _convert_failure_message(ext: str, log: str) -> str:
    fmt = ext.lstrip(".").upper() or "VIDEO"
    low = (log or "").lower()
    tricky = ext in {".rmvb", ".rm", ".wmv"} or any(
        token in low
        for token in (
            "realmedia",
            "rv10",
            "rv20",
            "rv30",
            "rv40",
            "cook",
            "wmv1",
            "wmv2",
            "wmv3",
            "wmav",
            "mss1",
            "mss2",
            "vc1",
        )
    )
    if tricky or "unknown decoder" in low or "could not find codec" in low:
        return (
            f"Could not decode {fmt} video. "
            "ffmpeg may be missing codecs for this format. "
            "Original file was not modified."
        )
    if "invalid data" in low or "error opening input" in low:
        return (
            f"Could not open {fmt} video (file may be corrupt or unsupported). "
            "Original file was not modified."
        )
    # Keep a short ffmpeg hint when available
    hint = ""
    for line in (log or "").splitlines():
        line = line.strip()
        if line.lower().startswith("error") or "error while" in line.lower():
            hint = line[:160]
            break
    if hint:
        return f"Could not convert {fmt} to MP4: {hint}. Original file was not modified."
    return f"Could not convert {fmt} to MP4. Original file was not modified."


def _prepare_local_audio(job: dict, ffmpeg: Path, src: Path, out_dir: Path) -> tuple[Path, bool]:
    """Prepare local audio for whisper + HTML <audio> playback.

    Never wraps MP3/M4A into a fake MP4. Keeps the original format for playback;
    whisper still receives a 16 kHz mono WAV via _extract_wav.
    Returns (playback_path, copy_into_lesson).
    """
    src = Path(src).resolve()
    ext = src.suffix.lower()
    if ext not in _AUDIO_EXTS:
        raise RuntimeError(f"Unsupported audio format (supported: {_SUPPORTED_AUDIO_LABEL})")

    _set_status(job, "converting", "正在读取音频…", progress_percent=None)
    try:
        _assert_media_readable(src, kind="audio")
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError("无法读取这个音频文件") from exc

    job["converted"] = False
    job["media_kind"] = "audio"
    _write_job(job)

    # Browser uploads live under processing/uploads — copy into the job/lesson
    # so cleanup of staging never breaks playback. Finder-picked originals stay
    # as symlink (same pattern as native MP4).
    under_processing = False
    try:
        under_processing = PROCESSING_DIR.resolve() in src.resolve().parents
    except OSError:
        under_processing = False

    if under_processing or ext not in _NATIVE_AUDIO_PLAYBACK_EXTS:
        dest = out_dir / f"audio{ext if ext in _NATIVE_AUDIO_PLAYBACK_EXTS else '.mp3'}"
        if dest.exists() or dest.is_symlink():
            try:
                dest.unlink()
            except OSError:
                pass
        shutil.copy2(src, dest)
        _set_status(job, "converting", "音频已就绪", progress_percent=None)
        return dest, True

    _set_status(job, "converting", "音频已就绪", progress_percent=None)
    return src, False


def _prepare_local_video(job: dict, ffmpeg: Path, src: Path, out_dir: Path) -> tuple[Path, bool]:
    """Return (playback_video, copy_video).

    - .mp4: use original path (symlink into lesson; never modify source)
    - other formats: ffmpeg → processing/<job>/video.mp4, then copy into lesson
    """
    src = Path(src).resolve()
    ext = src.suffix.lower()
    if ext not in _VIDEO_EXTS:
        raise RuntimeError(f"Unsupported format (supported: {_SUPPORTED_LABEL})")

    if ext in _NATIVE_PLAYBACK_EXTS:
        # Skip conversion for native MP4
        job["converted"] = False
        job["media_kind"] = "video"
        _set_status(job, "converting", "视频已就绪（MP4）", progress_percent=None)
        return src, False

    dest = out_dir / "video.mp4"
    if dest.exists() or dest.is_symlink():
        try:
            dest.unlink()
        except OSError:
            pass

    phase_started = time.time()
    _set_status(
        job,
        "converting",
        "正在转换视频…",
        progress_percent=None,
    )
    job["converted"] = True
    job["media_kind"] = "video"
    _write_job(job)

    # 1) Prefer remux/stream-copy when container allows
    cmd_copy = [
        str(ffmpeg),
        "-hide_banner",
        "-y",
        "-i",
        str(src),
        "-map",
        "0:v:0?",
        "-map",
        "0:a:0?",
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    proc = _popen(job["job_id"], cmd_copy)
    code, log = _wait_proc(
        job["job_id"],
        proc,
        status="converting",
        message="正在转换视频…",
    )
    ok = code == 0 and dest.is_file() and dest.stat().st_size > 0

    # 2) Re-encode when remux fails (common for avi/wmv/rmvb/mkv)
    if not ok:
        if dest.exists():
            try:
                dest.unlink()
            except OSError:
                pass
        cmd_enc = [
            str(ffmpeg),
            "-hide_banner",
            "-y",
            "-i",
            str(src),
            "-map",
            "0:v:0?",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        _set_status(
            job,
            "converting",
            "正在转换视频…",
            progress_percent=None,
        )
        proc = _popen(job["job_id"], cmd_enc)
        code, log = _wait_proc(
            job["job_id"],
            proc,
            status="converting",
            message="正在转换视频…",
        )
        ok = code == 0 and dest.is_file() and dest.stat().st_size > 0
        if not ok:
            if dest.exists():
                try:
                    dest.unlink()
                except OSError:
                    pass
            raise RuntimeError(_convert_failure_message(ext, log))

    job["prepare_sec"] = round(time.time() - phase_started, 2)
    job["converted_path"] = str(dest)
    _set_status(job, "converting", "视频已转换", progress_percent=None)
    return dest, True


def _cleanup_temp_converted(out_dir: Path, *, converted: bool) -> None:
    """Remove temporary converted MP4 from processing/ after it was copied into a lesson."""
    if not converted:
        return
    temp = out_dir / "video.mp4"
    try:
        if temp.is_file() and not temp.is_symlink():
            temp.unlink()
    except OSError:
        pass


def _run_job(job_id: str) -> None:
    job = get_job(job_id)
    if not job:
        return
    out_dir = _job_dir(job_id)
    source = job.get("source") or "url"
    job_started = time.time()
    converted = False
    try:
        ffmpeg = find_ffmpeg()
        wcli = find_whisper_cli()
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found on this Mac")
        if not wcli:
            raise RuntimeError("whisper-cli not found (Buzz.app whisper.cpp binary)")

        _check_cancelled(job_id)

        copy_video = True
        source_video_path: str | None = None
        media_kind = "video"

        if source == "local":
            src = Path(job["local_path"])
            if not src.is_file():
                raise RuntimeError(f"Media file not found: {src}")
            source_video_path = str(src.resolve())
            ext = src.suffix.lower()
            if ext in _AUDIO_EXTS:
                video, copy_video = _prepare_local_audio(job, ffmpeg, src, out_dir)
                media_kind = "audio"
                job["media_kind"] = "audio"
            else:
                video, copy_video = _prepare_local_video(job, ffmpeg, src, out_dir)
                media_kind = "video"
                job["media_kind"] = "video"
            converted = bool(job.get("converted"))
            if not job.get("title"):
                job["title"] = title_from_filename(src.name)
                _write_job(job)
        else:
            yt_dlp = find_yt_dlp()
            if not yt_dlp:
                raise RuntimeError("yt-dlp not found on this Mac")
            url = job["url"]
            video, media_kind = _acquire_url_media(job, yt_dlp, url, out_dir)
            copy_video = True
            # Audio from yt-dlp still uses existing wrap-to-mp4 inside _download_video.
            # BBC/direct audio path returns raw mp3 and keeps media_kind=audio.

        job["video_path"] = str(video)
        _write_job(job)
        _check_cancelled(job_id)

        model = ensure_model(job)
        _check_cancelled(job_id)

        wav, _ = _extract_wav(job, ffmpeg, video, out_dir)
        job["wav_path"] = str(wav)
        _write_job(job)
        _check_cancelled(job_id)

        srt, _ = _transcribe(job, wcli, model, wav, out_dir)
        srt = _normalize_srt(srt, out_dir)
        job["srt_path"] = str(srt)
        job["segment_count"] = _count_cues(srt)
        _write_job(job)
        _check_cancelled(job_id)

        print("[WORKOUT] creating", flush=True)
        _set_status(job, "creating", "正在创建课程…", progress_percent=None)
        display_title = (job.get("title") or "").strip() or title_from_filename(Path(video).name)
        lesson_lang = job.get("language") or "auto"
        if lesson_lang == "auto":
            lesson_lang = job.get("detected_language") or "auto"
        meta = create_lesson_from_files(
            video_src=video,
            srt_src=srt,
            title=display_title,
            category_id=job.get("category_id"),
            language=lesson_lang,
            copy_video=copy_video,
            source_video_path=source_video_path,
            media_kind=job.get("media_kind") or media_kind,
        )
        # Copy word timings into the lesson (karaoke highlight).
        try:
            from .lessons import lesson_dir as _lesson_dir
            from .word_timing import copy_words_into_lesson

            words_src = Path(job.get("words_path") or (out_dir / "words.json"))
            if copy_words_into_lesson(_lesson_dir(meta["lesson_id"]), words_src):
                print(f"[WORKOUT] words.json copied → {meta['lesson_id']}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"[WORKOUT] words.json copy skipped: {exc}", flush=True)

        # Lesson now owns a copy of the converted MP4 — drop processing temp.
        _cleanup_temp_converted(out_dir, converted=converted)

        # Local bilingual split only (no cloud translation).
        try:
            from .local_zh_subs import apply_local_zh_for_lesson

            zh_info = apply_local_zh_for_lesson(meta["lesson_id"])
            if zh_info.get("count"):
                print(f"[WORKOUT] local zh cues={zh_info.get('count')} mode={zh_info.get('mode')}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"[WORKOUT] local zh skipped: {exc}", flush=True)

        print("[WORKOUT] ready", flush=True)
        _set_status(
            job,
            "ready",
            "完成",
            lesson_id=meta["lesson_id"],
            lesson_title=meta.get("title"),
            error=None,
            elapsed_sec=int(time.time() - job_started),
            progress_percent=100,
        )
    except JobCancelled:
        job = get_job(job_id) or job
        _set_status(job, "cancelled", "Cancelled", error="Cancelled")
    except Exception as exc:  # noqa: BLE001
        msg = str(exc).strip() or "Import failed"
        if not msg.lower().startswith("transcription failed") and "transcrib" in msg.lower():
            msg = f"Transcription failed: {msg}"
        if len(msg) > 280:
            msg = msg[:277] + "..."
        print(f"[JOB] error: {msg}", flush=True)
        job = get_job(job_id) or job
        if (get_job(job_id) or {}).get("status") == "cancelled":
            return
        _set_status(job, "error", msg, error=msg)
    finally:
        _clear_proc(job_id)


def start_url_import(
    *,
    url: str,
    title: str | None = None,
    category_id: str | None = None,
    cookies: str | None = None,
) -> dict:
    clean_url = validate_url(url)
    tools = tool_status()
    if not tools["ready"]:
        missing = [k for k in ("yt_dlp", "ffmpeg", "whisper_cli") if not tools.get(k)]
        raise RuntimeError(f"Missing tools: {', '.join(missing)}")

    cookie_choice = normalize_cookies_choice(cookies if cookies is not None else load_cookies_pref())
    # Validate file choice early
    if cookie_choice == "file" and not find_cookie_file():
        raise RuntimeError(
            "未找到 cookies.txt。请导出后放到：\n"
            f"  {_COOKIE_FILE_CANDIDATES[0]}\n"
            f"或 {_COOKIE_FILE_CANDIDATES[1]}"
        )
    if cookie_choice not in {"auto", "none", "file"}:
        save_cookies_pref(cookie_choice)
    elif cookie_choice == "auto":
        # keep existing pref; auto will try it first
        pass
    else:
        save_cookies_pref(cookie_choice)

    job_id = uuid.uuid4().hex[:12]
    out_dir = _job_dir(job_id)
    if out_dir.exists():
        job_id = uuid.uuid4().hex
        out_dir = _job_dir(job_id)
    out_dir.mkdir(parents=True, exist_ok=False)

    job = {
        "job_id": job_id,
        "source": "url",
        "url": clean_url,
        "title": (title or "").strip() or None,
        "category_id": (category_id or "").strip() or None,
        "cookies": cookie_choice,
        "model": MODEL_NAME,
        "language": LANGUAGE,
        "status": "queued",
        "message": "开始处理…",
        "error": None,
        "lesson_id": None,
        "elapsed_sec": 0,
        "progress_percent": None,
        "created_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
        "tools": tools,
    }
    _cancel_flags[job_id] = threading.Event()
    _write_job(job)
    threading.Thread(target=_run_job, args=(job_id,), daemon=True, name=f"url-import-{job_id}").start()
    return job


def start_local_import(
    *,
    path: str,
    title: str | None = None,
    category_id: str | None = None,
    language: str | None = None,
) -> dict:
    """Import a local video or audio file via the whisper-cli pipeline."""
    tools = tool_status()
    if not tools["ready_local"]:
        missing = [k for k in ("ffmpeg", "whisper_cli") if not tools.get(k)]
        raise RuntimeError(f"Missing tools: {', '.join(missing)}")

    local_path = validate_local_video_path(path)
    lang = normalize_language(language, default="auto")
    spec = model_spec_for_language(lang)
    kind = "audio" if local_path.suffix.lower() in _AUDIO_EXTS else "video"

    job_id = uuid.uuid4().hex[:12]
    out_dir = _job_dir(job_id)
    if out_dir.exists():
        job_id = uuid.uuid4().hex
        out_dir = _job_dir(job_id)
    out_dir.mkdir(parents=True, exist_ok=False)

    job = {
        "job_id": job_id,
        "source": "local",
        "url": "",
        "local_path": str(local_path),
        "title": (title or "").strip() or None,
        "category_id": (category_id or "").strip() or None,
        "model": spec["name"],
        "language": lang,
        "language_label": language_label(lang),
        "media_kind": kind,
        "status": "queued",
        "message": "开始处理…",
        "error": None,
        "lesson_id": None,
        "elapsed_sec": 0,
        "progress_percent": None,
        "created_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
        "tools": tools,
    }
    _cancel_flags[job_id] = threading.Event()
    _write_job(job)
    threading.Thread(target=_run_job, args=(job_id,), daemon=True, name=f"local-import-{job_id}").start()
    return job


def stage_uploaded_video(*, filename: str, data: bytes | None = None, src_path: Path | None = None) -> dict:
    """Save a browser-uploaded video/audio into processing/uploads and return probe info."""
    name = Path(filename or "upload.mp4").name
    ext = Path(name).suffix.lower()
    if ext not in _MEDIA_EXTS:
        raise ValueError(
            f"文件类型不支持（当前后缀 {Path(name).suffix!r}）。"
            f"支持：{_SUPPORTED_LABEL}"
        )
    staging = PROCESSING_DIR / "uploads"
    staging.mkdir(parents=True, exist_ok=True)
    dest = staging / f"{uuid.uuid4().hex[:12]}_{name}"
    if src_path is not None:
        src = Path(src_path)
        if not src.is_file():
            raise ValueError("Empty file")
        shutil.move(str(src), str(dest))
    else:
        if not data:
            raise ValueError("Empty file")
        dest.write_bytes(data)
    info = probe_video(dest)
    print(
        f"[LOCAL UPLOAD] original={name!r} saved={info['path']!r} "
        f"size={info['size_bytes']} suffix={info['ext']!r} media_kind={info['media_kind']}",
        flush=True,
    )
    return info


def benchmark_local_mp4(video: Path, out_dir: Path) -> dict:
    """Time extract + transcribe for a local MP4 (no download / no workout)."""
    video = Path(video).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    job_id = out_dir.name
    job = {
        "job_id": job_id,
        "url": "",
        "status": "queued",
        "message": "开始处理…",
        "error": None,
        "lesson_id": None,
        "elapsed_sec": 0,
        "progress_percent": None,
        "created_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
        "tools": tool_status(),
        "model": MODEL_NAME,
        "language": LANGUAGE,
    }
    _cancel_flags[job_id] = threading.Event()
    _write_job(job)

    ffmpeg = find_ffmpeg()
    wcli = find_whisper_cli()
    if not ffmpeg or not wcli:
        raise RuntimeError("ffmpeg or whisper-cli missing")

    t_all = time.time()
    model = ensure_model(job)
    wav, extract_sec = _extract_wav(job, ffmpeg, video, out_dir)
    srt, transcribe_sec = _transcribe(job, wcli, model, wav, out_dir)
    srt = _normalize_srt(srt, out_dir)
    total = time.time() - t_all

    # duration via ffprobe if available
    duration = None
    try:
        probe = _run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video),
            ],
            timeout=30,
        )
        if probe.returncode == 0:
            duration = float((probe.stdout or "").strip())
    except Exception:
        pass

    return {
        "model": MODEL_NAME,
        "engine": str(wcli),
        "video": str(video),
        "video_duration_sec": round(duration, 2) if duration else None,
        "extract_sec": round(extract_sec, 2),
        "transcribe_sec": round(transcribe_sec, 2),
        "total_sec": round(total, 2),
        "srt_ok": srt.is_file() and srt.stat().st_size > 0,
        "segment_count": _count_cues(srt),
        "srt": str(srt),
        "model_was_ready": True,
    }
