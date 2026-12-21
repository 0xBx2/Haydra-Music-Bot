"""من فين بييجي الصوت.

باقي البوت محتاج حاجة واحدة من الملف ده: Track. التراك يا ملف على السيرفر،
يا لينك ffmpeg يقدر يفتحه.

المصادر اللي بتشتغل من السيرفر ده:
  * ساوند كلاود (سيرش أو لينك) — من غير كوكيز ولا حساب
  * لينك صوت مباشر أو محطة راديو
  * ملف على السيرفر
  * ملف تليجرام (بيتحمّل في handlers/playback.py)

يوتيوب مش موجود هنا بالقصد: يوتيوب رافض IP السيرفر، فأي resolver ليه
هيفشل قصاد المستخدم. لو حبيت تضيف موقع تاني، اكتب دالة هنا وسطر في resolve.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

from config import Config
from helpers.i18n import LocalizedError, default as default_strings

log = logging.getLogger(__name__)


class SourceError(LocalizedError):
    """مش قادر أحوّل اللي اتكتب لحاجة تتشغّل.

    بنرمي مفتاح ترجمة مش نص، عشان اللي عنده لغة الشات هو اللي يترجمه.
    """


@dataclass
class Track:
    """حاجة واحدة تتشغّل."""

    title: str
    target: str  # اللي ffmpeg بياخده: مسار ملف أو URL
    source: str = "url"  # soundcloud | radio | url | file | telegram
    duration: int = 0  # ثواني، 0 لو مش معروف
    webpage: str = ""  # صفحة التراك، عشان البلاي ليست تقدر ترجّعه بعدين
    requester_id: int = 0
    requester_name: str = ""

    @property
    def artist_title(self) -> tuple[str, str]:
        """ساوند كلاود بيسلّم العنوان «الفنان - الأغنية»، بنفصلهم للعرض."""
        if " - " in self.title:
            artist, _, rest = self.title.partition(" - ")
            if artist.strip() and rest.strip():
                return artist.strip(), rest.strip()
        return "", self.title


@dataclass
class Candidate:
    """نتيجة بحث، قبل ما ننزّلها."""

    title: str
    url: str
    duration: int = 0
    uploader: str = ""


BLOCKED_HOSTS = ("youtube.com", "youtu.be")

# ملفات صوت واضحة: مش محتاجين نسأل ffprobe، بنديها لـ ffmpeg على طول.
STREAM_SUFFIXES = (".mp3", ".m4a", ".opus", ".ogg", ".flac", ".wav", ".aac", ".m3u8")

SEARCH_TRIES = 5

BASE_OPTIONS = {
    "quiet": True,
    "no_warnings": True,
    "noprogress": True,
    "noplaylist": True,
    "retries": 2,
    "socket_timeout": 20,
}

# محطات مفتوحة، كلها HTTP عادي ومش محتاجة حساب.
STATIONS: list[tuple[str, str]] = [
    ("SomaFM Groove Salad", "https://ice1.somafm.com/groovesalad-128-mp3"),
    ("SomaFM Lush", "https://ice1.somafm.com/lush-128-mp3"),
    ("SomaFM Beat Blender", "https://ice1.somafm.com/beatblender-128-mp3"),
    ("Radio Paradise", "https://stream.radioparadise.com/mp3-128"),
    ("FIP", "https://icecast.radiofrance.fr/fip-midfi.mp3"),
    ("Zeno Chill", "https://stream.zeno.fm/0r0xa792kwzuv"),
]


def _looks_like_url(text: str) -> bool:
    return text.startswith(("http://", "https://"))


def mmss(seconds: int) -> str:
    if seconds <= 0:
        return default_strings()("common.unknown_duration")
    return f"{seconds // 60}:{seconds % 60:02d}"


def _clean_error(exc: Exception) -> tuple[str, dict]:
    """نحوّل استثناء yt-dlp لمفتاح ترجمة + معاملاته."""
    text = str(exc).replace("ERROR: ", "").strip()
    if "DRM" in text:
        return "src.drm", {}
    if "404" in text.splitlines()[0]:
        return "src.not_found_404", {}
    return "src.not_playable", {"reason": text.splitlines()[0][:200]}


def is_audio_stream(url: str) -> bool:
    """بلوكينج: ffprobe يقدر يفتح اللينك ده ويلاقي فيه صوت؟

    دي طريقة التعرف على الراديو واللينكات المباشرة. ffprobe من نفس عيلة
    ffmpeg اللي بتفك الصوت، فلو قراه يبقى التشغيل هيمشي.
    """
    command = [
        "ffprobe", "-v", "error",
        "-select_streams", "a:0",
        "-show_entries", "stream=codec_name",
        "-of", "csv=p=0",
        url,
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=12)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def _probe(url: str) -> dict:
    """بلوكينج: اسأل اللينك ده إيه، من غير ما تنزّل حاجة."""
    with yt_dlp.YoutubeDL({**BASE_OPTIONS, "skip_download": True}) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise SourceError("src.nothing_on_link")
    if info.get("_type") == "playlist":
        entries = info.get("entries") or []
        if not entries:
            raise SourceError("src.empty_playlist")
        info = entries[0]
    return info


def _fetch(info: dict, download_dir: Path) -> Track:
    """بلوكينج: نزّل أحسن صوت لحاجة عدّت الفحوصات."""
    url = info.get("webpage_url") or info.get("url")
    if not url:
        raise SourceError("src.no_download_link")

    options = {**BASE_OPTIONS, "format": "bestaudio/best",
               "outtmpl": str(download_dir / "%(id)s.%(ext)s")}
    with yt_dlp.YoutubeDL(options) as ydl:
        done = ydl.extract_info(url, download=True)

    path = Path(ydl.prepare_filename(done))
    if not path.exists():
        raise SourceError("src.download_missing")

    return Track(
        title=done.get("title") or path.stem,
        target=str(path),
        source="soundcloud",
        duration=int(done.get("duration") or 0),
        webpage=done.get("webpage_url") or url,
    )


def _too_long(seconds: int, limit: int) -> bool:
    return bool(seconds) and seconds > limit


# ---------- البحث ----------


def search(query: str, limit: int = SEARCH_TRIES) -> list[Candidate]:
    """بلوكينج: سيرش ساوند كلاود، من غير تنزيل."""
    with yt_dlp.YoutubeDL({**BASE_OPTIONS, "skip_download": True, "extract_flat": True}) as ydl:
        results = ydl.extract_info(f"scsearch{limit}:{query}", download=False)

    candidates = []
    for entry in results.get("entries") or []:
        if not entry or not entry.get("url"):
            continue
        candidates.append(
            Candidate(
                title=entry.get("title") or default_strings()("common.untitled"),
                url=entry["url"],
                duration=int(entry.get("duration") or 0),
                uploader=entry.get("uploader") or entry.get("channel") or "",
            )
        )
    return candidates[:limit]


def search_stations(query: str) -> list[Candidate]:
    """سيرش في محطات الراديو المدمجة بالاسم."""
    q = query.strip().lower()
    found = [
        Candidate(title=name, url=url, uploader="radio")
        for name, url in STATIONS
        if not q or q in name.lower()
    ]
    return found


# ---------- التحويل لتراك ----------


def resolve_url(url: str, limit_seconds: int, download_dir: Path) -> Track:
    """بلوكينج: لينك صفحة (ساوند كلاود وغيره) -> تراك منزّل."""
    try:
        info = _probe(url)
    except SourceError:
        raise
    except Exception as exc:
        key, params = _clean_error(exc)
        raise SourceError(key, **params) from exc

    duration = int(info.get("duration") or 0)
    if _too_long(duration, limit_seconds):
        raise SourceError("src.too_long", length=mmss(duration), limit=limit_seconds // 60)
    return _fetch(info, download_dir)


def resolve_candidate(candidate: Candidate, limit_seconds: int, download_dir: Path) -> Track:
    """بلوكينج: نتيجة بحث اختارها المستخدم -> تراك منزّل."""
    if candidate.uploader == "radio":
        return Track(title=candidate.title, target=candidate.url, source="radio")
    return resolve_url(candidate.url, limit_seconds, download_dir)


def make_stream_track(url: str, title: str = "") -> Track:
    return Track(
        title=title or urlparse(url).hostname or url,
        target=url,
        source="radio",
        webpage=url,
    )


async def resolve(query: str, config: Config, limit_seconds: int | None = None) -> Track:
    """المسار المختصر: نص المستخدم -> تراك، من غير خطوة اختيار.

    بيستخدمه الرد على ملف أو لينك مباشر. البحث بالاسم بيمر على search()
    وبعدين resolve_candidate() عشان المستخدم يختار.
    """
    limit = limit_seconds or config.max_track_seconds
    query = query.strip()
    if not query:
        raise SourceError("src.empty_query")

    local = Path(query)
    if local.is_file():
        return Track(title=local.stem, target=str(local), source="file")

    if _looks_like_url(query):
        host = (urlparse(query).hostname or "").lower()
        if any(host == blocked or host.endswith("." + blocked) for blocked in BLOCKED_HOSTS):
            raise SourceError("src.yt_blocked")
        is_audio = query.lower().endswith(STREAM_SUFFIXES) or await asyncio.to_thread(
            is_audio_stream, query
        )
        if is_audio:
            return make_stream_track(query)
        return await asyncio.to_thread(resolve_url, query, limit, config.download_dir)

    raise SourceError("src.name_needs_pick")
