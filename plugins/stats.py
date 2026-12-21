"""حالة البوت: /stats."""

from __future__ import annotations

import time

from pyrogram import Client, filters
from pyrogram.types import Message

from helpers.decorators import guarded
from helpers._utils import memory_line, uptime
from helpers.context import Ctx


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("stats"))
    @guarded
    async def stats(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.is_sudo(message.from_user.id):
            await message.reply_text(strings("perm.sudo_only"))
            return
        counts = await ctx.store.counts()
        await message.reply_text(
            strings(
                "admin.stats",
                uptime=uptime(time.time() - ctx.started_at, strings),
                chats=counts["chats"],
                playing=ctx.player.playing_count(),
                database=ctx.store.backend(),
                memory=memory_line(strings),
            )
        )
