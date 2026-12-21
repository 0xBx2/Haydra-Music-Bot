"""التصويت على التخطي: /voteskip."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import Message

from helpers.decorators import guarded
from helpers.context import Ctx


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command(["voteskip", "vskip"]) & filters.group)
    @guarded
    async def voteskip(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        result = await ctx.player.vote_skip(message.chat.id, message.from_user.id)
        if result.status == "disabled":
            await message.reply_text(strings("vote.disabled"))
        elif result.status == "nothing":
            await message.reply_text(strings("ctrl.nothing_playing"))
        elif result.status == "already":
            await message.reply_text(strings("vote.already"))
        elif result.status == "passed":
            await message.reply_text(strings("vote.passed"))
            await ctx.player.skip(message.chat.id)
        else:
            await message.reply_text(
                strings("vote.added", count=result.count, needed=result.needed)
            )

    # ---------- التحكم ----------
