"""أوامر البداية: /start و /help و /id."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import Message

from helpers.decorators import guarded
from helpers.context import Ctx


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("start"))
    @guarded
    async def start(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        await message.reply_text(strings("cmd.start", usage=strings("cmd.usage")))


    @bot.on_message(filters.command("help"))
    @guarded
    async def help_command(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        await message.reply_text(strings("cmd.usage"))


    @bot.on_message(filters.command("id"))
    @guarded
    async def chat_id(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        await message.reply_text(
            strings("cmd.id", chat=message.chat.id, user=message.from_user.id)
        )
