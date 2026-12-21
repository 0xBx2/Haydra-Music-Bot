"""أوامر البداية والمساعدة."""

from __future__ import annotations

import logging

from pyrogram import Client, filters
from pyrogram.types import Message

import texts
from context import Ctx
from handlers import guarded

log = logging.getLogger(__name__)


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("start"))
    @guarded
    async def start(_, message: Message) -> None:
        await message.reply_text(texts.START.format(usage=texts.USAGE))

    @bot.on_message(filters.command("help"))
    @guarded
    async def help_command(_, message: Message) -> None:
        await message.reply_text(texts.USAGE)

    @bot.on_message(filters.command("id"))
    @guarded
    async def chat_id(_, message: Message) -> None:
        # مفيد عشان تعرف chat_id بتاع الجروب
        await message.reply_text(
            f"chat_id: `{message.chat.id}`\nuser_id: `{message.from_user.id}`"
        )
