"""إعدادات كل جروب.

الإعدادات بتتخزن في document الجروب في Mongo (أو في الذاكرة لو مفيش قاعدة
بيانات). الافتراضي في storage.DEFAULT_SETTINGS، وأي مفتاح مش متسجل بيرجع
قيمته الافتراضية.
"""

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

    @bot.on_message(filters.command(["settings", "setting"]) & filters.group)
    @guarded
    async def show_settings(_, message: Message) -> None:
        settings = await ctx.store.get_settings(message.chat.id)
        chat = await ctx.store.get_chat(message.chat.id)
        await message.reply_text(
            texts.SETTINGS_CARD.format(
                max_duration=settings["max_duration_min"],
                vote=texts.ON if settings["vote_skip"] else texts.OFF,
                percent=settings["vote_percent"],
                source=texts.SOURCE_NAMES.get(settings["source"], settings["source"]),
                plays=chat.get("plays", 0),
            )
        )

    @bot.on_message(filters.command("setmax") & filters.group)
    @guarded
    async def set_max(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        argument = message.command[1] if len(message.command) > 1 else ""
        if not argument.isdigit() or not 1 <= int(argument) <= 180:
            await message.reply_text(texts.SET_MAX_USAGE)
            return
        await ctx.store.update_settings(message.chat.id, max_duration_min=int(argument))
        await message.reply_text(
            texts.SETTING_SAVED.format(name="أقصى مدة", value=f"{argument} دقيقة")
        )

    @bot.on_message(filters.command("setvote") & filters.group)
    @guarded
    async def set_vote(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return

        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument in ("on", "off"):
            await ctx.store.update_settings(message.chat.id, vote_skip=(argument == "on"))
            await message.reply_text(
                texts.SETTING_SAVED.format(
                    name="التصويت", value=texts.ON if argument == "on" else texts.OFF)
            )
            return

        if not argument.isdigit() or not 10 <= int(argument) <= 100:
            await message.reply_text(texts.SET_VOTE_USAGE)
            return
        await ctx.store.update_settings(message.chat.id, vote_percent=int(argument))
        await message.reply_text(
            texts.SETTING_SAVED.format(name="نسبة التصويت", value=f"{argument}%")
        )

    @bot.on_message(filters.command("setsource") & filters.group)
    @guarded
    async def set_source(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument not in texts.SOURCE_NAMES:
            await message.reply_text(texts.SET_SOURCE_USAGE)
            return
        await ctx.store.update_settings(message.chat.id, source=argument)
        await message.reply_text(
            texts.SETTING_SAVED.format(name="المصدر", value=texts.SOURCE_NAMES[argument])
        )
