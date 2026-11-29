"""Resolve public audio from BBC pages / direct audio URLs.

Does not bypass DRM or login. Only uses publicly linked media:
  - BBC Learning English "Download Audio" .mp3
  - BBC Sounds / BBC Audio play pages (podcast MP3 via playlist.json)
  - BBC programmes episode pages (same podcast MP3 path)
  - direct .mp3/.m4a/.wav URLs
"""

from __future__ import annotations

import html as html_lib
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlparse

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

_DIRECT_AUDIO_EXT = {".mp3", ".m4a", ".wav", ".ogg", ".aac", ".flac"}

_MP3_HREF_RE = re.compile(
    r"""href=["'](https?://[^"']+\.mp3(?:\?[^"']*)?)["']""",
    re.IGNORECASE,
)
_DOWNLOADS_MP3_RE = re.compile(
    r"""(https?://downloads\.bbc\.co\.uk/learningenglish/[^"'<\s]+\.mp3)""",
    re.IGNORECASE,
)
_OG_TITLE_RE = re.compile(
    r"""<meta\s+property=["']og:title["']\s+content=["']([^"']+)["']""",
    re.IGNORECASE,
)
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")
_BBC_PID_RE = re.compile(r"(p[0-9a-z]{7,})", re.IGNORECASE)
_BBC_PLAY_PATH_RE = re.compile(
    r"^/(?:audio|sounds)/play/(p[0-9a-z]{7,})/?$",
    re.IGNORECASE,
)
_BBC_PROGRAMMES_PATH_RE = re.compile(
    r"^/programmes/(p[0-9a-z]{7,})/?$",
    re.IGNORECASE,
)

# Public podcast download redirect (same as BBC RSS enclosure).
_PODCAST_MP3_TMPL = (
    "https://open.live.bbc.co.uk/mediaselector/6/redir/version/2.0/"
    "mediaset/audio-nondrm-download-rss-low/proto/https/vpid/{vpid}.mp3"
)


def _is_bbc_host(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    return "bbc.co.uk" in host or "bbc.com" in host


def is_direct_audio_url(url: str) -> bool:
    path = urlparse(url).path.lower()
    return any(path.endswith(ext) for ext in _DIRECT_AUDIO_EXT)


def is_bbc_learning_english_url(url: str) -> bool:
    if not _is_bbc_host(url):
        return False
    path = (urlparse(url).path or "").lower()
    return "/learningenglish" in path


def is_bbc_sounds_live_url(url: str) -> bool:
    """Live radio streams — not supported (no single downloadable episode file)."""
    if not _is_bbc_host(url):
        return False
    path = (urlparse(url).path or "").lower()
    return "/audio/play/live/" in path or "/sounds/play/live/" in path


def is_bbc_audio_play_url(url: str) -> bool:
    """bbc.com/audio/play/<pid> or bbc.co.uk/sounds/play/<pid> episode pages."""
    if not _is_bbc_host(url) or is_bbc_sounds_live_url(url):
        return False
    path = urlparse(url).path or ""
    return bool(_BBC_PLAY_PATH_RE.match(path))


def is_bbc_programmes_episode_url(url: str) -> bool:
    if not _is_bbc_host(url):
        return False
    path = urlparse(url).path or ""
    return bool(_BBC_PROGRAMMES_PATH_RE.match(path))


def should_try_audio_page(url: str) -> bool:
    """Use audio-page resolver before / instead of yt-dlp for these URLs."""
    return (
        is_direct_audio_url(url)
        or is_bbc_learning_english_url(url)
        or is_bbc_audio_play_url(url)
        or is_bbc_programmes_episode_url(url)
        or is_bbc_sounds_live_url(url)
    )


def extract_bbc_episode_pid(url: str) -> str | None:
    path = urlparse(url).path or ""
    for regex in (_BBC_PLAY_PATH_RE, _BBC_PROGRAMMES_PATH_RE):
        m = regex.match(path)
        if m:
            return m.group(1).lower()
    m = _BBC_PID_RE.search(path)
    return m.group(1).lower() if m else None


def _fetch_html(url: str, *, timeout: float = 45.0) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _fetch_json(url: str, *, timeout: float = 45.0) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json,text/javascript,*/*;q=0.8",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    text = raw.decode("utf-8", errors="replace")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise RuntimeError("Unexpected JSON response")
    return data


def _clean_title(raw: str) -> str:
    text = html_lib.unescape(_TAG_RE.sub(" ", raw or ""))
    text = re.sub(r"\s+", " ", text).strip()
    # "BBC Learning English - Learning English from the News / TITLE"
    if " / " in text:
        text = text.split(" / ")[-1].strip()
    if text.lower().startswith("bbc learning english - "):
        text = text[len("BBC Learning English - ") :].strip()
    if text.lower().startswith("bbc audio | "):
        text = text[len("BBC Audio | ") :].strip()
    return text[:200]


def extract_title_from_html(page_html: str) -> str | None:
    m = _OG_TITLE_RE.search(page_html or "")
    if m:
        t = _clean_title(m.group(1))
        if t:
            return t
    m = _H1_RE.search(page_html or "")
    if m:
        t = _clean_title(m.group(1))
        if t:
            return t
    return None


def extract_mp3_urls(page_html: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for regex in (_DOWNLOADS_MP3_RE, _MP3_HREF_RE):
        for m in regex.finditer(page_html or ""):
            u = m.group(1).strip()
            if u not in seen:
                seen.add(u)
                found.append(u)
    return found


def _title_from_audio_url(audio_url: str) -> str | None:
    name = urlparse(audio_url).path.rsplit("/", 1)[-1]
    stem = re.sub(r"\.[a-z0-9]+$", "", name, flags=re.I)
    # 260812_LEFTN_rare_solar_eclipse_download → rare solar eclipse
    stem = re.sub(r"^\d{6}_", "", stem)
    stem = re.sub(r"^LEFTN_", "", stem, flags=re.I)
    stem = re.sub(r"_download$", "", stem, flags=re.I)
    stem = stem.replace("_", " ").strip()
    return stem[:200] if stem else None


def _podcast_mp3_url(vpid: str) -> str:
    return _PODCAST_MP3_TMPL.format(vpid=vpid.strip().lower())


def _title_from_playlist(playlist: dict) -> str | None:
    ver = playlist.get("defaultAvailableVersion")
    if not isinstance(ver, dict):
        return None
    smp = ver.get("smpConfig")
    if isinstance(smp, dict):
        title = smp.get("title")
        if isinstance(title, str) and title.strip():
            return _clean_title(title)
    return None


def _title_from_programmes_json(data: dict) -> str | None:
    prog = data.get("programme")
    if not isinstance(prog, dict):
        return None
    title = prog.get("title")
    parent = prog.get("parent")
    brand = None
    if isinstance(parent, dict):
        # sometimes nested as parent.programme.title
        inner = parent.get("programme") if isinstance(parent.get("programme"), dict) else parent
        if isinstance(inner, dict):
            brand = inner.get("title")
    parts = []
    if isinstance(brand, str) and brand.strip():
        parts.append(brand.strip())
    if isinstance(title, str) and title.strip():
        parts.append(title.strip())
    if not parts:
        return None
    return _clean_title(" | ".join(parts))


def _vpid_from_playlist(playlist: dict) -> str | None:
    ver = playlist.get("defaultAvailableVersion")
    if isinstance(ver, dict):
        pid = ver.get("pid")
        if isinstance(pid, str) and _BBC_PID_RE.fullmatch(pid.strip()):
            return pid.strip().lower()
        smp = ver.get("smpConfig")
        if isinstance(smp, dict):
            items = smp.get("items")
            if isinstance(items, list):
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    for key in ("vpid", "pid"):
                        val = item.get(key)
                        if isinstance(val, str) and _BBC_PID_RE.fullmatch(val.strip()):
                            return val.strip().lower()
    versions = playlist.get("allAvailableVersions")
    if isinstance(versions, list):
        for ver in versions:
            if not isinstance(ver, dict):
                continue
            pid = ver.get("pid")
            if isinstance(pid, str) and _BBC_PID_RE.fullmatch(pid.strip()):
                return pid.strip().lower()
    return None


def resolve_bbc_sounds_episode(url: str) -> dict:
    """Resolve BBC Audio / Sounds / programmes episode → public podcast MP3."""
    if is_bbc_sounds_live_url(url):
        raise RuntimeError("BBC 直播电台链接暂不支持，请使用单集播客页面（非 /live/）")

    pid = extract_bbc_episode_pid(url)
    if not pid:
        raise RuntimeError("无法从 BBC 链接中识别节目 ID")

    playlist_url = f"https://www.bbc.co.uk/programmes/{pid}/playlist.json"
    try:
        playlist = _fetch_json(playlist_url)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"无法读取 BBC playlist ({exc.code})") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"无法读取 BBC playlist: {exc}") from exc

    vpid = _vpid_from_playlist(playlist)
    if not vpid:
        raise RuntimeError("该 BBC 节目没有可公开下载的播客音频版本")

    title = _title_from_playlist(playlist)
    try:
        prog = _fetch_json(f"https://www.bbc.co.uk/programmes/{pid}.json")
        title = _title_from_programmes_json(prog) or title
    except Exception:  # noqa: BLE001
        pass

    audio_url = _podcast_mp3_url(vpid)
    return {
        "audio_url": audio_url,
        "title": title,
        "page_url": url,
        "source": "bbc-sounds-podcast",
        "episode_pid": pid,
        "vpid": vpid,
        "playlist_url": playlist_url,
    }


def resolve_bbc_learning_english(url: str) -> dict:
    try:
        page_html = _fetch_html(url)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"无法读取 BBC 页面 ({exc.code})") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"无法读取 BBC 页面: {exc}") from exc

    mp3s = extract_mp3_urls(page_html)
    if not mp3s:
        raise RuntimeError("BBC 页面上未找到可公开下载的 MP3 音频链接")

    from_file = _title_from_audio_url(mp3s[0])
    from_page = extract_title_from_html(page_html)
    # Prefer descriptive download filename when page og:title is a short section label.
    title = from_file
    if from_page and (not from_file or len(from_page) > len(from_file) + 8):
        title = from_page
    if from_page and from_file and len(from_page) <= 24 and len(from_file) > len(from_page):
        title = from_file
    return {
        "audio_url": mp3s[0],
        "title": title,
        "page_url": url,
        "source": "bbc-learning-english",
        "candidates": mp3s,
    }


def resolve_audio_source(url: str) -> dict:
    """Return {audio_url, title, page_url, source} or raise RuntimeError."""
    clean = (url or "").strip()
    if not clean:
        raise RuntimeError("Empty URL")

    if is_direct_audio_url(clean):
        title = _title_from_audio_url(clean)
        return {
            "audio_url": clean,
            "title": title,
            "page_url": clean,
            "source": "direct-audio",
        }

    if is_bbc_sounds_live_url(clean):
        raise RuntimeError("BBC 直播电台链接暂不支持，请使用单集播客页面（非 /live/）")

    if is_bbc_audio_play_url(clean) or is_bbc_programmes_episode_url(clean):
        return resolve_bbc_sounds_episode(clean)

    if is_bbc_learning_english_url(clean):
        return resolve_bbc_learning_english(clean)

    raise RuntimeError("Not a supported BBC audio / direct audio URL")


def download_audio_file(audio_url: str, dest: "Path", *, timeout: float = 300.0) -> "Path":
    from pathlib import Path

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        audio_url,
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if not data or len(data) < 1000:
        raise RuntimeError("音频下载失败（文件过小）")
    dest.write_bytes(data)
    return dest
