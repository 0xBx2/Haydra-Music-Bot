"""أزرار الكيبورد المشتركة.

كل زرار شايل callback_data بشكل `بادئة:فعل[:وسيط]`، والهاندلر بيقراها.
الملف ده مافيهوش أي منطق — بيبني الأزرار بس، عشان الواجهة تبقى في مكان واحد.
"""

from __future__ import annotations

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from helpers.i18n import Strings

CONTROL = "ctl"
HELP = "help"
QUEUE = "q"
SETTINGS = "set"

HELP_SECTIONS = ("play", "controls", "queue", "playlists", "settings", "admin", "extra")
QUEUE_PAGE_SIZE = 8


def controls_keyboard(strings: Strings, paused: bool = False) -> InlineKeyboardMarkup:
    """أزرار التحكم تحت كارت اللي بيتشغّل دلوقتي."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(strings("btn.resume") if paused else strings("btn.pause"),
                                 callback_data=f"{CONTROL}:resume" if paused else f"{CONTROL}:pause"),
            InlineKeyboardButton(strings("btn.skip"), callback_data=f"{CONTROL}:skip"),
            InlineKeyboardButton(strings("btn.stop"), callback_data=f"{CONTROL}:stop"),
        ],
        [
            InlineKeyboardButton(strings("btn.loop"), callback_data=f"{CONTROL}:loop"),
            InlineKeyboardButton(strings("btn.queue"), callback_data=f"{CONTROL}:queue"),
        ],
    ])


def help_keyboard(strings: Strings, current: str = "") -> InlineKeyboardMarkup:
    """أقسام /help، كل واحد زرار، والقسم المفتوح معلّم."""
    rows, row = [], []
    for section in HELP_SECTIONS:
        label = strings(f"help.section_{section}")
        if section == current:
            label = f"• {label}"
        row.append(InlineKeyboardButton(label, callback_data=f"{HELP}:{section}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton(strings("btn.close"), callback_data=f"{HELP}:close")])
    return InlineKeyboardMarkup(rows)


def queue_keyboard(strings: Strings, page: int, pages: int) -> InlineKeyboardMarkup | None:
    """تنقّل بين صفحات الطابور، لو فيه أكتر من صفحة."""
    if pages <= 1:
        return None
    row = []
    if page > 1:
        row.append(InlineKeyboardButton(strings("btn.prev"), callback_data=f"{QUEUE}:{page - 1}"))
    row.append(InlineKeyboardButton(f"{page}/{pages}", callback_data=f"{QUEUE}:{page}"))
    if page < pages:
        row.append(InlineKeyboardButton(strings("btn.next"), callback_data=f"{QUEUE}:{page + 1}"))
    return InlineKeyboardMarkup([row,
                                 [InlineKeyboardButton(strings("btn.close"),
                                                       callback_data=f"{QUEUE}:close")]])


def settings_keyboard(strings: Strings, settings: dict) -> InlineKeyboardMarkup:
    """إعدادات الجروب كأزرار بدل نص جاف."""
    vote = "on" if settings.get("vote_skip") else "off"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"{strings('btn.vote')}: {strings('common.' + vote)}",
                              callback_data=f"{SETTINGS}:vote")],
        [InlineKeyboardButton(f"{strings('btn.source')}: "
                              f"{strings('settings.source_' + settings['source'])}",
                              callback_data=f"{SETTINGS}:source")],
        [InlineKeyboardButton(strings("btn.language"), callback_data=f"{SETTINGS}:lang"),
         InlineKeyboardButton(f"{strings('btn.autoleave')}: "
                              f"{strings('common.on' if settings.get('autoleave', True) else 'common.off')}",
                              callback_data=f"{SETTINGS}:autoleave")],
        [InlineKeyboardButton(f"{strings('btn.cleanmode')}: "
                              f"{strings('common.on' if settings.get('cleanmode') else 'common.off')}",
                              callback_data=f"{SETTINGS}:cleanmode"),
         InlineKeyboardButton(strings("btn.close"), callback_data=f"{SETTINGS}:close")],
    ])


def start_keyboard(strings: Strings, username: str = "") -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(strings("btn.help"), callback_data=f"{HELP}:play")]]
    if username:
        rows.insert(0, [InlineKeyboardButton(
            strings("btn.add_group"), url=f"https://t.me/{username}?startgroup=true")])
    return InlineKeyboardMarkup(rows)


def queue_page(player, strings: Strings, chat_id: int, page: int = 1):
    """نص صفحة من الطابور + أزرارها. بترجّع (نص، كيبورد أو None)."""
    queue = player.queue(chat_id)
    current = queue.current()
    upcoming = queue.upcoming(queue.total()) if queue.total() else []
    pages = max(1, -(-len(upcoming) // QUEUE_PAGE_SIZE))
    page = min(max(1, page), pages)

    if current is None and not upcoming:
        return strings("queue.empty"), None

    lines = [strings("queue.header", count=queue.total(),
                     loop=strings(f"ctrl.loop_{queue.loop}"))]
    if current is not None:
        lines.append(strings("queue.now", title=current.title))

    start = (page - 1) * QUEUE_PAGE_SIZE
    for index, track in enumerate(upcoming[start:start + QUEUE_PAGE_SIZE], start=start + 1):
        lines.append(strings("queue.next", index=index, title=track.title,
                             duration=track.duration and f"{track.duration // 60}:"
                             f"{track.duration % 60:02d}" or ""))
    if pages > 1:
        lines.append(strings("queue.page", page=page, pages=pages))
    return "\n".join(lines), queue_keyboard(strings, page, pages)
