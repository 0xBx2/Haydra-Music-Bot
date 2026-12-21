"""Settings, read once from .env.

Nothing in this file talks to Telegram. If something is missing it stops
right away with a message that says what to put in .env, instead of failing
later inside a handler where the error is hard to read.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from helpers import i18n

load_dotenv()

log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent


class ConfigError(RuntimeError):
    """A setting is missing or malformed."""


def _text(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(i18n.default()("err.cfg.api_id_empty").replace("API_ID", name))
    return value


def _optional_int(name: str) -> int | None:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw else None


def _id_list(name: str) -> list[int]:
    """A space- or comma-separated list of numeric ids, e.g. SUDO_USERS."""
    raw = os.getenv(name, "").replace(",", " ").split()
    ids = []
    for piece in raw:
        try:
            ids.append(int(piece))
        except ValueError:
            raise ConfigError(i18n.default()("err.cfg.ids", name=name, value=repr(piece)))
    return ids


def _path(name: str, default: str) -> Path:
    """مسار نسبي بيبقى جنب البوت، والمطلق زي ما هو."""
    path = Path(os.getenv(name, default).strip())
    return path if path.is_absolute() else BASE_DIR / path


def _dir(name: str, default: str) -> Path:
    path = Path(os.getenv(name, default).strip())
    if not path.is_absolute():
        path = BASE_DIR / path
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass(frozen=True)
class Config:
    api_id: int
    api_hash: str
    bot_token: str
    session_string: str
    owner_id: int | None
    sudo_ids: list[int] = field(default_factory=list)
    download_dir: Path = BASE_DIR / "downloads"
    cache_dir: Path = BASE_DIR / "cache"
    max_track_seconds: int = 15 * 60
    telegram_max_mb: int = 60
    max_parallel_downloads: int = 2
    download_cache_mb: int = 1500
    download_ttl_days: int = 7
    thumb_font: str = ""
    card_style: str = "portrait"
    avatar_path: Path = field(default_factory=lambda: BASE_DIR / "assets" / "avatar.jpg")
    yt_cookies: Path = field(default_factory=lambda: BASE_DIR / "cookies.txt")
    mongodb_uri: str | None = None

    @property
    def yt_cookies_ready(self) -> bool:
        """فيه ملف كوكيز يوتيوب على السيرفر؟"""
        return self.yt_cookies.is_file()


def load() -> Config:
    try:
        api_id = int(_text("API_ID"))
    except ValueError as exc:
        raise ConfigError(i18n.default()("err.cfg.api_id_number")) from exc

    return Config(
        api_id=api_id,
        api_hash=_text("API_HASH"),
        bot_token=_text("BOT_TOKEN"),
        session_string=_text("SESSION_STRING"),
        owner_id=_optional_int("OWNER_ID"),
        sudo_ids=_id_list("SUDO_USERS"),
        download_dir=_dir("DOWNLOAD_DIR", "downloads"),
        cache_dir=_dir("CACHE_DIR", "cache"),
        max_track_seconds=int(os.getenv("MAX_TRACK_MINUTES", "15").strip()) * 60,
        telegram_max_mb=int(os.getenv("TELEGRAM_MAX_MB", "60").strip()),
        max_parallel_downloads=max(1, int(os.getenv("MAX_PARALLEL_DOWNLOADS", "2").strip())),
        download_cache_mb=max(0, int(os.getenv("DOWNLOAD_CACHE_MB", "1500").strip())),
        download_ttl_days=max(0, int(os.getenv("DOWNLOAD_TTL_DAYS", "7").strip())),
        thumb_font=os.getenv("THUMB_FONT", "").strip(),
        card_style=os.getenv("CARD_STYLE", "portrait").strip() or "portrait",
        avatar_path=_path("AVATAR_PATH", "assets/avatar.jpg"),
        yt_cookies=_path("YT_COOKIES", "cookies.txt"),
        mongodb_uri=os.getenv("MONGODB_URI", "").strip() or None,
    )


def report_cookies(config: Config) -> None:
    """سطر واحد في اللوج يقول فيه كوكيز يوتيوب موجودة ولا لأ."""
    if config.yt_cookies_ready:
        log.info("🍪 كوكيز يوتيوب موجودة (%s) — يوتيوب شغّال.", config.yt_cookies)
    else:
        log.info("🍪 مفيش %s — يوتيوب هيترفض. حط الملف جنب البوت لو عايزه.",
                 config.yt_cookies.name)
