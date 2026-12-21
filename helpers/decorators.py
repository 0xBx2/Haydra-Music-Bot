"""ديكوريتورز مشتركة."""

from __future__ import annotations

import asyncio
import functools
import logging

from helpers import i18n

log = logging.getLogger(__name__)

# بتحطها plugins عند التسجيل: async (chat_id) -> bool
_blacklist_check = None

# بتحطها plugins: async (chat_id) -> عدد ثواني المسح، أو None لو مقفول
_cleanmode_lookup = None


def set_blacklist_check(check) -> None:
    global _blacklist_check
    _blacklist_check = check


def set_cleanmode_lookup(lookup) -> None:
    global _cleanmode_lookup
    _cleanmode_lookup = lookup


def _chat_id(update):
    """رقم الشات من رسالة أو من ضغطة زرار، من غير ما نفترض الشكل."""
    message = getattr(update, "message", None) or update
    chat = getattr(message, "chat", None)
    return getattr(chat, "id", None)


def guarded(func):
    """ماتسيبش خطأ يعدّي من غير ما المستخدم يعرف."""

    @functools.wraps(func)
    async def wrapper(client, update, *args, **kwargs):
        try:
            if _blacklist_check is not None:
                chat_id = _chat_id(update)
                if chat_id is not None and await _blacklist_check(chat_id):
                    await _refuse(update, "black.refused")
                    return None
            result = await func(client, update, *args, **kwargs)
            await _schedule_clean(update, result)
            return result
        except Exception as exc:
            log.exception("handler %s failed", func.__name__)
            message = i18n.default()("err.unknown", error=str(exc)[:160])
            try:
                if hasattr(update, "reply_text"):
                    await update.reply_text(message)
                elif getattr(update, "message", None) is not None:
                    await update.message.reply_text(message)
            except Exception:
                pass
            return None

    return wrapper


async def _refuse(update, key: str) -> None:
    """رد واحد قصير من غير ما نكشف تفاصيل."""
    message = getattr(update, "message", None) or update
    text = i18n.default()(key)
    try:
        if hasattr(message, "reply_text"):
            await message.reply_text(text)
    except Exception:
        pass


async def _schedule_clean(update, result) -> None:
    """لو الشات مفعّل فيه المسح التلقائي: امسح الأمر ورد البوت بعد شوية."""
    if _cleanmode_lookup is None or getattr(update, "data", None) is not None:
        return
    chat_id = _chat_id(update)
    if chat_id is None:
        return
    try:
        delay = await _cleanmode_lookup(chat_id)
    except Exception:
        return
    if delay is None:
        return
    message = getattr(update, "message", None) or update
    if hasattr(message, "delete"):
        asyncio.create_task(_delete_later(message, delay))
    if result is not None and hasattr(result, "delete"):
        asyncio.create_task(_delete_later(result, delay))


async def _delete_later(message, seconds: int) -> None:
    """امسح رسالة بعد شوية. أي خطأ هنا مش مهم ومش بيوقف حاجة."""
    try:
        await asyncio.sleep(seconds)
        await message.delete()
    except asyncio.CancelledError:
        raise
    except Exception:
        pass
