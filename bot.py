"""نقطة البداية. شغّله بـ: python bot.py

عميلين تليجرام، لأن تليجرام محتاج كده:

  bot        حساب البوت اللي الناس بتكتبله الأوامر
  assistant  حساب عادي بيدخل الفويس شات ويبث الصوت

الملفات بالترتيب اللي تقرا بيه:

  config.py       بيقرا .env، ومش بيكلم حد
  i18n.py         محمّل اللغات
  strings/        كل الكلام: ar.py و en.py (قواميس مفتاح -> نص)
  storage.py      Mongo (أو الذاكرة): إعدادات، بلاي ليستات، سودو
  sources.py      نص/لينك -> Track
  playqueue.py    منطق الطابور لوحده
  calls.py        فويس شات (py-tgcalls)
  thumbs.py       كارت «بيتشغّل دلوقتي» بخمس ستايلات
  permissions.py  مين مسموحله يعمل إيه
  player.py       المايسترو: طابور + فويس + كارت
  handlers/       الأوامر نفسها
  bot.py          أنت هنا: بنوصل كل ده ببعض
"""

from __future__ import annotations

import asyncio
import logging
import shutil

from pyrogram import Client
from pyrogram.methods.utilities.idle import idle

import config as config_module
from helpers import i18n
from core import limits, sources
from core.calls import VoiceChat
from helpers.context import Ctx
from plugins import register_all
from helpers.permissions import Permissions
from core.player import Player
from core.storage import Storage
from helpers.thumbs import Thumbnails

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("musicbot")


def check_ffmpeg() -> None:
    """py-tgcalls بيبث عن طريق ffmpeg، فلازم الاتنين موجودين."""
    missing = [name for name in ("ffmpeg", "ffprobe") if shutil.which(name) is None]
    if missing:
        raise config_module.ConfigError(
            i18n.default()("err.cfg.ffmpeg", missing=" و ".join(missing))
        )


def build_clients(cfg: config_module.Config) -> tuple[Client, Client]:
    bot = Client(
        "bot",
        api_id=cfg.api_id,
        api_hash=cfg.api_hash,
        bot_token=cfg.bot_token,
    )
    assistant = Client(
        "assistant",
        api_id=cfg.api_id,
        api_hash=cfg.api_hash,
        session_string=cfg.session_string,
        in_memory=True,  # الجلسة في .env، مش في ملف على السيرفر
    )
    return bot, assistant


async def main() -> None:
    check_ffmpeg()
    cfg = config_module.load()
    config_module.report_cookies(cfg)
    sources.configure_cookies(cfg.yt_cookies)  # يوتيوب شغّال بس لو الملف موجود
    limits.configure(cfg.max_parallel_downloads)  # كام تنزيل في نفس الوقت
    cache = sources.configure_cache(
        cfg.download_dir, cfg.download_cache_mb * 1024 * 1024, cfg.download_ttl_days
    )
    log.info("🗄️ كاش التنزيلات: %.1f ميجا مستخدمة من %s",
             cache.size() / 1048576, cfg.download_cache_mb)
    log.info("⬇️ أقصى تنزيلات في نفس الوقت: %s", limits.limit())

    bot, assistant = build_clients(cfg)
    store = Storage(cfg.mongodb_uri)
    await store.connect()  # مش قاتل: بترجع للذاكرة لو مفيش

    voice = VoiceChat(assistant)
    thumbs = Thumbnails(cfg.cache_dir, cfg.thumb_font, cfg.avatar_path, cfg.card_style)
    player = Player(bot, voice, store, thumbs, cfg)
    perms = Permissions(bot, store, cfg.owner_id, cfg.sudo_ids)

    ctx = Ctx(
        bot=bot,
        assistant=assistant,
        config=cfg,
        store=store,
        voice=voice,
        player=player,
        perms=perms,
        thumbs=thumbs,
    )

    voice.on_finished(player.on_finished)
    idle_watch = asyncio.create_task(player.autoleave_watch())
    register_all(ctx)

    try:
        await bot.start()
    except Exception as exc:
        raise config_module.ConfigError(
            i18n.default()("err.cfg.bot_login", error=type(exc).__name__)
        ) from exc

    try:
        await assistant.start()
    except Exception as exc:
        raise config_module.ConfigError(
            i18n.default()("err.cfg.assistant_login", error=type(exc).__name__)
        ) from exc

    await voice.start()

    me = await bot.get_me()
    log.info("bot @%s is running", me.username)
    try:
        await idle()
    finally:
        idle_watch.cancel()
        await store.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except config_module.ConfigError as exc:
        raise SystemExit(i18n.default()("err.cfg.prefix", error=exc))
    except KeyboardInterrupt:
        pass
