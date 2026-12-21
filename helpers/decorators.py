"""ديكوريتورز مشتركة."""

from __future__ import annotations

import functools
import logging

from helpers import i18n

log = logging.getLogger(__name__)


def guarded(func):
    """ماتسيبش خطأ يعدّي من غير ما المستخدم يعرف."""

    @functools.wraps(func)
    async def wrapper(client, update, *args, **kwargs):
        try:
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
