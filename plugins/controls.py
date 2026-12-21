"""التحكم في اللي شغّال: /skip /pause /resume /stop /np، وأزرار الكارت."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message

from helpers.context import Ctx
from helpers.decorators import guarded
from helpers.ui import CONTROL, controls_keyboard, queue_page


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command(["skip", "next"]) & filters.group)
    @guarded
    async def skip(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.skip(message.chat.id):
            await message.reply_text(strings("ctrl.nothing_playing"))
            return
        await message.reply_text(strings("ctrl.skipped"))

    @bot.on_message(filters.command("pause") & filters.group)
    @guarded
    async def pause(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.pause(message.chat.id):
            await message.reply_text(strings("ctrl.nothing_playing"))
            return
        await message.reply_text(strings("ctrl.paused"))

    @bot.on_message(filters.command("resume") & filters.group)
    @guarded
    async def resume(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.resume(message.chat.id):
            await message.reply_text(strings("ctrl.nothing_playing"))
            return
        await message.reply_text(strings("ctrl.resumed"))

    @bot.on_message(filters.command(["stop", "end", "leave"]) & filters.group)
    @guarded
    async def stop(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.stop(message.chat.id):
            await message.reply_text(strings("ctrl.not_in_call"))
            return
        await message.reply_text(strings("ctrl.stopped"))

    @bot.on_message(filters.command(["np", "now", "nowplaying"]) & filters.group)
    @guarded
    async def now_playing(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        track = await ctx.player.now_playing(message.chat.id)
        if track is None:
            await message.reply_text(strings("np.nothing"))
            return
        await ctx.player.send_card(message.chat.id, track, 0)

    # ---------- أزرار الكارت ----------

    @bot.on_callback_query(filters.regex(rf"^{CONTROL}:"))
    @guarded
    async def control_button(_, query: CallbackQuery) -> None:
        chat_id = query.message.chat.id
        strings = await ctx.strings(chat_id)
        action = query.data.split(":", 1)[1]

        if not await ctx.perms.can_control(chat_id, query.from_user.id):
            await query.answer(strings("perm.admins_only"), show_alert=True)
            return

        queue = ctx.player.queue(chat_id)
        paused = queue.paused

        if action == "pause":
            if await ctx.player.pause(chat_id):
                await query.answer(strings("ctrl.paused"))
                await query.message.edit_reply_markup(controls_keyboard(strings, True))
            else:
                await query.answer(strings("ctrl.nothing_playing"), show_alert=True)
        elif action == "resume":
            if await ctx.player.resume(chat_id):
                await query.answer(strings("ctrl.resumed"))
                await query.message.edit_reply_markup(controls_keyboard(strings, False))
            else:
                await query.answer(strings("ctrl.nothing_playing"), show_alert=True)
        elif action == "skip":
            if await ctx.player.skip(chat_id):
                await query.answer(strings("ctrl.skipped"))
            else:
                await query.answer(strings("ctrl.nothing_playing"), show_alert=True)
        elif action == "stop":
            if await ctx.player.stop(chat_id):
                await query.answer(strings("ctrl.stopped"))
                await query.message.edit_reply_markup(None)
            else:
                await query.answer(strings("ctrl.not_in_call"), show_alert=True)
        elif action == "loop":
            order = {"off": "one", "one": "all", "all": "off"}
            queue.loop = order.get(queue.loop, "off")
            await query.answer(strings("ctrl.loop_set",
                                       mode=strings(f"ctrl.loop_{queue.loop}")))
        elif action == "queue":
            text, keyboard = queue_page(ctx.player, strings, chat_id, 1)
            await query.answer()
            await query.message.reply_text(text, reply_markup=keyboard)
        else:
            await query.answer(strings("ctl.card_gone"), show_alert=True)
