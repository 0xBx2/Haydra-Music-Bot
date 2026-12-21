"""الطابور: /queue /loop /shuffle /clear."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message

from helpers.context import Ctx
from helpers.decorators import guarded
from helpers.ui import QUEUE, queue_page


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("queue") & filters.group)
    @guarded
    async def show_queue(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        text, keyboard = queue_page(ctx.player, strings, message.chat.id, 1)
        await message.reply_text(text, reply_markup=keyboard)

    @bot.on_callback_query(filters.regex(rf"^{QUEUE}:"))
    @guarded
    async def queue_page_button(_, query: CallbackQuery) -> None:
        chat_id = query.message.chat.id
        strings = await ctx.strings(chat_id)
        argument = query.data.split(":", 1)[1]
        if argument == "close":
            await query.answer()
            await query.message.delete()
            return
        try:
            page = int(argument)
        except ValueError:
            await query.answer(strings("ctl.card_gone"), show_alert=True)
            return
        text, keyboard = queue_page(ctx.player, strings, chat_id, page)
        await query.answer()
        await query.message.edit_text(text, reply_markup=keyboard)

    @bot.on_message(filters.command("loop") & filters.group)
    @guarded
    async def loop(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument not in ("off", "one", "all"):
            await message.reply_text(strings("ctrl.loop_usage"))
            return
        ctx.player.queue(message.chat.id).loop = argument
        await message.reply_text(strings("ctrl.loop_set", mode=strings(f"ctrl.loop_{argument}")))


    @bot.on_message(filters.command("shuffle") & filters.group)
    @guarded
    async def shuffle(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        ctx.player.queue(message.chat.id).shuffle()
        await message.reply_text(strings("ctrl.shuffled"))


    @bot.on_message(filters.command("clear") & filters.group)
    @guarded
    async def clear(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        removed = ctx.player.queue(message.chat.id).clear()
        await ctx.voice.leave(message.chat.id)
        await message.reply_text(strings("ctrl.cleared", count=removed))

    # ---------- في الخاص ----------
