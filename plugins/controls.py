"""التحكم في اللي شغّال: /skip /pause /resume /stop /np."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import Message

from helpers.decorators import guarded
from helpers.context import Ctx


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

    # ---------- التصويت ----------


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

    # ---------- الطابور والكارت ----------


    @bot.on_message(filters.command(["np", "now", "nowplaying"]) & filters.group)
    @guarded
    async def now_playing(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        track = await ctx.player.now_playing(message.chat.id)
        if track is None:
            await message.reply_text(strings("np.nothing"))
            return
        await ctx.player.send_card(message.chat.id, track, 0)

    # ---------- التكرار والخلط ----------
