"""حاجات صغيرة مشتركة: باراميتر الأمر، صاحب الطلب، الكيبورد، معلومات السيرفر."""

from __future__ import annotations

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from helpers.i18n import Strings


def argument_of(message: Message) -> str:
    return " ".join(message.command[1:]).strip()


def keyboard(prefix: str, key: str, labels: list[str]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(label, callback_data=f"{prefix}:{key}:{index}")]
        for index, label in enumerate(labels)
    ]
    return InlineKeyboardMarkup(rows)


def target_of(message: Message) -> tuple[int, str] | None:
    """الشخص المقصود: بالرد عليه، أو بالرقم في الأمر."""
    reply = message.reply_to_message
    if reply is not None and reply.from_user is not None:
        return reply.from_user.id, reply.from_user.first_name
    if len(message.command) > 1 and message.command[1].lstrip("-").isdigit():
        user_id = int(message.command[1])
        return user_id, str(user_id)
    return None


def uptime(seconds: float, strings: Strings) -> str:
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, _ = divmod(rest, 60)
    if hours:
        return strings("admin.uptime_hours", hours=hours, minutes=minutes)
    return strings("admin.uptime_minutes", minutes=minutes)


def memory_line(strings: Strings) -> str:
    """الذاكرة المستخدمة من /proc، من غير أي مكتبة زيادة."""
    try:
        with open("/proc/self/status", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return strings("admin.memory_mb", value=int(line.split()[1]) // 1024)
    except OSError:
        pass
    return strings("common.unknown_duration")
