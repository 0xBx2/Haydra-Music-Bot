"""الطابور: /queue /loop /shuffle /clear."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import Message

from core.sources import mmss
from helpers.decorators import guarded
from helpers.context import Ctx


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("queue") & filters.group)
    @guarded
    async def show_queue(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        queue = ctx.player.queue(message.chat.id)
        if queue.is_empty():
            await message.reply_text(strings("queue.empty"))
            return

        lines = [strings("queue.header", count=queue.total(),
                         loop=strings(f"ctrl.loop_{queue.loop}"))]
        current = queue.current()
        if current is not None:
            lines.append(strings("queue.now", title=current.title))

        upcoming = queue.upcoming(10)
        for index, track in enumerate(upcoming, start=1):
            lines.append(strings("queue.next", index=index, title=track.title,
                                 duration=mmss(track.duration)))

        rest = queue.total() - (1 if current else 0) - len(upcoming)
        if rest > 0:
            lines.append(strings("queue.more", count=rest))
        await message.reply_text("\n".join(lines))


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
