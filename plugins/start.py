"""أوامر البداية: /start و /help و /id، وأزرار قسم الأوامر."""

from __future__ import annotations

import time

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message

from helpers import i18n
from helpers.decorators import guarded
from helpers.context import Ctx
from helpers.ui import HELP, HELP_SECTIONS, help_keyboard, start_keyboard


def _uptime(seconds: float, strings) -> str:
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, _ = divmod(rest, 60)
    if hours:
        return strings("admin.uptime_hours", hours=hours, minutes=minutes)
    return strings("admin.uptime_minutes", minutes=minutes)


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    async def _start_text(strings) -> str:
        counts = await ctx.store.counts()
        return strings(
            "start.body",
            uptime=_uptime(time.time() - ctx.started_at, strings),
            chats=counts["chats"],
            playing=ctx.player.playing_count(),
        )

    @bot.on_message(filters.command("start"))
    @guarded
    async def start(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        try:
            me = await bot.get_me()
            username = me.username or ""
            bot_name = me.first_name or "Haydra"
        except Exception:
            username, bot_name = "", "Haydra"
        await message.reply_text(
            strings("start.title", name=bot_name) + "\n\n" + await _start_text(strings),
            reply_markup=start_keyboard(strings, username),
        )

    @bot.on_message(filters.command("help"))
    @guarded
    async def help_command(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        await message.reply_text(
            strings("help.choose"),
            reply_markup=help_keyboard(strings),
        )

    @bot.on_callback_query(filters.regex(rf"^{HELP}:"))
    @guarded
    async def help_callback(_, query: CallbackQuery) -> None:
        chat_id = query.message.chat.id
        strings = await ctx.strings(chat_id)
        section = query.data.split(":", 1)[1]

        if section == "close":
            await query.answer()
            await query.message.delete()
            return
        if section not in HELP_SECTIONS:
            await query.answer(strings("ctl.card_gone"), show_alert=True)
            return

        await query.answer()
        await query.message.edit_text(
            strings("help.title", section=strings(f"help.section_{section}"))
            + "\n\n" + strings(f"help.body_{section}"),
            reply_markup=help_keyboard(strings, section),
        )

    @bot.on_message(filters.command("id"))
    @guarded
    async def chat_id(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        await message.reply_text(
            strings("cmd.id", chat=message.chat.id, user=message.from_user.id)
        )
