"""ديكوريتورز مشتركة."""

from __future__ import annotations

import functools
import logging

from helpers import i18n

log = logging.getLogger(__name__)

# بتحطها plugins عند التسجيل: async (chat_id) -> bool
_blacklist_check = None


def set_blacklist_check(check) -> None:
    global _blacklist_check
    _blacklist_check = check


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
            return await func(client, update, *args, **kwargs)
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
