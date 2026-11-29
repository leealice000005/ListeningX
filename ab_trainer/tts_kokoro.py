"""Local Kokoro TTS via kokoro-onnx (offline, Apple Silicon friendly)."""

from __future__ import annotations

import os
import threading
from pathlib import Path

from .lessons import ROOT

MODEL_DIR = ROOT / "data" / "models" / "kokoro"
ONNX_NAME = "kokoro-v1.0.onnx"
VOICES_NAME = "voices-v1.0.bin"
ONNX_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.0/kokoro-v1.0.onnx"
)
VOICES_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.0/voices-v1.0.bin"
)

# Curated voices for the UI (real Kokoro voice ids).
READING_VOICES: list[dict] = [
    {"id": "bm_george", "label": "British Male", "lang": "en-gb"},
    {"id": "bf_emma", "label": "British Female", "lang": "en-gb"},
    {"id": "am_michael", "label": "American Male", "lang": "en-us"},
    {"id": "af_heart", "label": "American Female", "lang": "en-us"},
]

_lock = threading.Lock()
_engine = None


def model_paths() -> tuple[Path, Path]:
    return MODEL_DIR / ONNX_NAME, MODEL_DIR / VOICES_NAME


def models_ready() -> bool:
    onnx, voices = model_paths()
    return onnx.is_file() and voices.is_file() and onnx.stat().st_size > 1_000_000


def ensure_kokoro_models(*, progress_cb=None) -> tuple[Path, Path]:
    """Download ONNX + voices once into ab_trainer/data/models/kokoro/."""
    import urllib.request

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    onnx, voices = model_paths()
    for dest, url, label in (
        (onnx, ONNX_URL, "Kokoro ONNX"),
        (voices, VOICES_URL, "Kokoro voices"),
    ):
        if dest.is_file() and dest.stat().st_size > 1_000_000:
            continue
        if progress_cb:
            progress_cb(f"正在下载 {label}…")
        tmp = dest.with_suffix(dest.suffix + ".partial")
        try:
            urllib.request.urlretrieve(url, tmp)
            tmp.replace(dest)
        finally:
            if tmp.is_file():
                try:
                    tmp.unlink()
                except OSError:
                    pass
    if not models_ready():
        raise RuntimeError("Kokoro 模型下载失败，请检查网络后重试")
    return onnx, voices


def voice_meta(voice_id: str) -> dict:
    for v in READING_VOICES:
        if v["id"] == voice_id:
            return v
    return READING_VOICES[0]


def get_engine():
    global _engine
    with _lock:
        if _engine is not None:
            return _engine
        try:
            from kokoro_onnx import Kokoro
        except ImportError as exc:
            raise RuntimeError(
                "未安装 kokoro-onnx。请在项目 .venv 中执行: pip install kokoro-onnx soundfile"
            ) from exc
        onnx, voices = ensure_kokoro_models()
        # Help phonemizer find Homebrew espeak-ng on Mac.
        brew_data = "/opt/homebrew/share/espeak-ng-data"
        if Path(brew_data).is_dir():
            os.environ.setdefault("ESPEAK_DATA_PATH", brew_data)
        _engine = Kokoro(str(onnx), str(voices))
        return _engine


def synthesize_to_wav(
    text: str,
    dest: Path,
    *,
    voice: str = "bm_george",
    speed: float = 1.0,
) -> Path:
    """Synthesize one paragraph to a WAV file (24 kHz)."""
    import soundfile as sf

    text = (text or "").strip()
    if not text:
        raise ValueError("empty text")
    meta = voice_meta(voice)
    engine = get_engine()
    samples, sample_rate = engine.create(
        text,
        voice=meta["id"],
        speed=float(speed) or 1.0,
        lang=meta["lang"],
    )
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(dest), samples, sample_rate)
    return dest


def tts_status() -> dict:
    onnx, voices = model_paths()
    return {
        "engine": "kokoro-onnx",
        "model": "Kokoro-82M",
        "ready": models_ready(),
        "onnx_path": str(onnx),
        "voices_path": str(voices),
        "voices": READING_VOICES,
        "offline_after_download": True,
        "license": "Apache-2.0",
    }
