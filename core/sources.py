"""من فين بييجي الصوت.

باقي البوت محتاج حاجة واحدة من الملف ده: Track. التراك يا ملف على السيرفر،
يا لينك ffmpeg يقدر يفتحه.

المصادر اللي بتشتغل من السيرفر ده:
  * ساوند كلاود (سيرش أو لينك) — من غير كوكيز ولا حساب، وده الافتراضي
  * يوتيوب — بس لو فيه ملف كوكيز (YT_COOKIES، الافتراضي cookies.txt)
  * لينك صوت مباشر أو محطة راديو
  * ملف على السيرفر
  * ملف تليجرام (بيتحمّل في plugins/play.py)

يوتيوب: جوجل بتبلوك IP السيرفرات، فمن غير كوكيز حساب حقيقي يوتيوب بيرفض
("Sign in to confirm you're not a bot"). الكوكيز بتتقرا من ملف Netscape
مصدّر من المتصفح، وبتتبعت لكل نداء yt-dlp لو الملف موجود. لو الملف مش
موجود، أو yt-dlp رفضه، بنرمي مفتاح ترجمة بيقول للمستخدم يعمل إيه بالظبط.

لو حبيت تضيف موقع تاني، اكتب دالة هنا وسطر في resolve.
"""

from __future__ import annotations

import asyncio
import json
import logging
import subprocess
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

from config import Config
from core.cache import DownloadCache
from helpers import netguard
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
    artwork: str = ""  # لينك غلاف الأغنية، بيتنزّل وقت رسم الكارت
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


YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")

# ملف الكوكيز اللي بيتبعت لكل نداء yt-dlp. None يعني مفيش ملف.
_cookies: Path | None = None
_cache: DownloadCache | None = None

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


def configure_cache(directory: Path, max_bytes: int, ttl_days: int) -> DownloadCache:
    """كاش التنزيلات. بيتنده من bot.py عند التشغيل."""
    global _cache
    _cache = DownloadCache(directory, max_bytes, max(0, int(ttl_days)) * 86400)
    return _cache


def cache() -> DownloadCache | None:
    return _cache


def configure_cookies(path: Path | None) -> Path | None:
    """بنقول للملف ده فين ملف كوكيز يوتيوب. بيتنده من bot.py عند التشغيل."""
    global _cookies
    _cookies = Path(path) if path and Path(path).is_file() else None
    return _cookies


def cookies_available() -> bool:
    return _cookies is not None


def _options(extra: dict | None = None) -> dict:
    """خيارات yt-dlp، ومعاها الكوكيز لو الملف موجود."""
    options = dict(BASE_OPTIONS)
    if _cookies is not None:
        options["cookiefile"] = str(_cookies)
    if extra:
        options.update(extra)
    return options


def _is_youtube(url_or_host: str) -> bool:
    host = url_or_host.lower()
    if "://" in host:
        host = (urlparse(host).hostname or "").lower()
    return any(host == name or host.endswith("." + name) for name in YOUTUBE_HOSTS)


def _looks_like_url(text: str) -> bool:
    return text.startswith(("http://", "https://"))


def _guard(url: str, probe: bool = True) -> None:
    """بلوكينج: اللينك ده مسموح البوت يفتحه؟

    الحراسة نفسها في helpers/netguard.py. هنا بنحوّل الرفض لمفتاح ترجمة
    من غير ما نقول للمستخدم إيه العنوان اللي اترفض ولا ليه.
    """
    try:
        netguard.check_url_sync(url, probe=probe)
    except netguard.BlockedTarget:
        log.warning("refused a link: target is not public")
        raise SourceError("src.blocked_link") from None


async def _guard_async(url: str, probe: bool = True) -> None:
    await asyncio.to_thread(_guard, url, probe)


def mmss(seconds: int) -> str:
    if seconds <= 0:
        return default_strings()("common.unknown_duration")
    return f"{seconds // 60}:{seconds % 60:02d}"


# كلام yt-dlp لما يوتيوب يرفض: فحص البوت، أو ملف كوكيز مش صالح
COOKIE_TROUBLE = (
    "not a bot",
    "sign in to confirm",
    "confirm your age",
    "does not look like a netscape",
    "cookies are no longer valid",
    "login required",
    "this video requires login",
)


# أخطاء بتعدّي لو حاولنا تاني: الشبكة قطعت، الموقع زحم، السيرفر تعب
TRANSIENT_MARKERS = (
    "timed out",
    "timeout",
    "connection reset",
    "connection aborted",
    "connection refused",
    "temporary failure",
    "unable to download",
    "too many requests",
    "http error 5",
    "http error 429",
    "503",
    "502",
    "504",
)

RETRY_DELAYS = (1.5, 4.0)  # ثواني بين المحاولات


def _is_transient(exc: Exception) -> bool:
    """الخطأ ده يستاهل محاولة تانية، ولا هيفضل يفشل زي ما هو؟"""
    text = str(exc).lower()
    if any(marker in text for marker in COOKIE_TROUBLE):
        return False  # كوكيز مش هتتصلح بمحاولة تانية
    if "drm" in text or "private" in text or "unavailable" in text:
        return False
    return any(marker in text for marker in TRANSIENT_MARKERS)


def _clean_error(exc: Exception) -> tuple[str, dict]:
    """نحوّل استثناء yt-dlp لمفتاح ترجمة + معاملاته."""
    text = str(exc).replace("ERROR: ", "").strip()
    lower = text.lower()
    if any(marker in lower for marker in COOKIE_TROUBLE):
        # فيه كوكيز ومرفوضة، ولا مفيش كوكيز خالص؟ الرسالة بتختلف.
        return ("src.yt_cookies_rejected" if _cookies else "src.yt_needs_cookies"), {}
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
    with yt_dlp.YoutubeDL(_options({"skip_download": True})) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise SourceError("src.nothing_on_link")
    if info.get("_type") == "playlist":
        entries = info.get("entries") or []
        if not entries:
            raise SourceError("src.empty_playlist")
        info = entries[0]
    return info


def _oembed_artwork(page_url: str) -> str:
    """غلاف الأغنية من oEmbed، لو yt-dlp مجابش صورة.

    ده endpoint عام من ساوند كلاود، بيرجّع صورة 500×500 من غير أي مفتاح.
    """
    if not page_url:
        return ""
    api = "https://soundcloud.com/oembed?" + urllib.parse.urlencode(
        {"format": "json", "url": page_url}
    )
    try:
        request = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=12) as response:
            data = json.loads(response.read())
        return data.get("thumbnail_url") or ""
    except Exception:
        return ""


def _track_from_info(info: dict, path: Path, webpage: str) -> Track:
    """تراك من بيانات الموقع + الملف اللي على القرص."""
    artwork = info.get("thumbnail") or ""
    if not artwork:
        artwork = _oembed_artwork(webpage)
    return Track(
        title=info.get("title") or path.stem,
        target=str(path),
        source="youtube" if _is_youtube(webpage) else "soundcloud",
        duration=int(info.get("duration") or 0),
        webpage=webpage,
        artwork=artwork,
    )


def _fetch(info: dict, download_dir: Path) -> Track:
    """بلوكينج: نزّل أحسن صوت لحاجة عدّت الفحوصات.

    لو نفس التراك اتنزّل قبل كده ولسه في الكاش، بنرجّعه من غير تنزيل.
    """
    url = info.get("webpage_url") or info.get("url")
    if not url:
        raise SourceError("src.no_download_link")

    if _cache is not None:
        cached = _cache.lookup(str(info.get("id") or ""))
        if cached is not None:
            _cache.touch(cached)
            log.info("♻️ من الكاش: %s", cached.name)
            return _track_from_info(info, cached, info.get("webpage_url") or url)

    options = _options({"format": "bestaudio/best",
                        "outtmpl": str(download_dir / "%(id)s.%(ext)s")})
    done = None
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                done = ydl.extract_info(url, download=True)
            break
        except Exception as exc:
            if attempt == len(RETRY_DELAYS) or not _is_transient(exc):
                raise
            wait = RETRY_DELAYS[attempt]
            log.warning("⬇️ تنزيل فشل (%s)، محاولة تانية بعد %.1f ثانية",
                        type(exc).__name__, wait)
            time.sleep(wait)

    path = Path(ydl.prepare_filename(done))
    if not path.exists():
        raise SourceError("src.download_missing")

    if _cache is not None:
        _cache.store(path)

    return _track_from_info(done, path, done.get("webpage_url") or url)


def _too_long(seconds: int, limit: int) -> bool:
    return bool(seconds) and seconds > limit


# ---------- البحث ----------


def search(query: str, limit: int = SEARCH_TRIES, provider: str = "soundcloud") -> list[Candidate]:
    """بلوكينج: سيرش، من غير تنزيل. ساوند كلاود افتراضي، ويوتيوب لو الكوكيز موجودة."""
    if provider == "youtube" and not cookies_available():
        raise SourceError("src.yt_needs_cookies")
    prefix = "ytsearch" if provider == "youtube" else "scsearch"
    try:
        with yt_dlp.YoutubeDL(_options({"skip_download": True, "extract_flat": True})) as ydl:
            results = ydl.extract_info(f"{prefix}{limit}:{query}", download=False)
    except Exception as exc:
        key, params = _clean_error(exc)
        raise SourceError(key, **params) from exc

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


def resolve_url(url: str, limit_seconds: int, download_dir: Path,
                check: bool = True) -> Track:
    """بلوكينج: لينك صفحة (ساوند كلاود، يوتيوب، غيره) -> تراك منزّل.

    check=False لما اللي بينادي يكون فحص اللينك خلاص (resolve بيفحص مرة).
    """
    if check:
        _guard(url)
    if _is_youtube(url) and not cookies_available():
        raise SourceError("src.yt_needs_cookies")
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
        if _is_youtube(query) and not cookies_available():
            raise SourceError("src.yt_needs_cookies")
        await _guard_async(query)
        is_audio = query.lower().endswith(STREAM_SUFFIXES) or await asyncio.to_thread(
            is_audio_stream, query
        )
        if is_audio:
            return make_stream_track(query)
        return await asyncio.to_thread(resolve_url, query, limit, config.download_dir, False)

    raise SourceError("src.name_needs_pick")
