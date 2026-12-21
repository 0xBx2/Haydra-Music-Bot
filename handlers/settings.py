"""إعدادات كل جروب.

الإعدادات بتتخزن في document الجروب في Mongo (أو في الذاكرة لو مفيش قاعدة
بيانات). الافتراضي في storage.DEFAULT_SETTINGS، وأي مفتاح مش متسجل بيرجع
قيمته الافتراضية.

فيه إعداد اللغة كمان: بيتحفظ لكل جروب، وكل الرسايل بعد كده بتطلع بلغة
الشات.
"""

from __future__ import annotations

import logging

from pyrogram import Client, filters
from pyrogram.types import Message

import i18n
from context import Ctx
from handlers import guarded

log = logging.getLogger(__name__)


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command(["settings", "setting"]) & filters.group)
    @guarded
    async def show_settings(_, message: Message) -> None:
        chat_id = message.chat.id
        strings = await ctx.strings(chat_id)
        settings = await ctx.store.get_settings(chat_id)
        chat = await ctx.store.get_chat(chat_id)
        await message.reply_text(
            strings(
                "settings.card",
                max_duration=settings["max_duration_min"],
                vote=strings("common.on") if settings["vote_skip"] else strings("common.off"),
                percent=settings["vote_percent"],
                source=strings(f"settings.source_{settings['source']}"),
                language=i18n.name(settings["language"]),
                plays=chat.get("plays", 0),
            )
        )

    @bot.on_message(filters.command("setmax") & filters.group)
    @guarded
    async def set_max(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        argument = message.command[1] if len(message.command) > 1 else ""
        if not argument.isdigit() or not 1 <= int(argument) <= 180:
            await message.reply_text(strings("settings.set_max_usage"))
            return
        await ctx.store.update_settings(message.chat.id, max_duration_min=int(argument))
        await message.reply_text(
            strings("settings.saved", name=strings("settings.name_max"),
                    value=strings("common.minutes", value=argument))
        )

    @bot.on_message(filters.command("setvote") & filters.group)
    @guarded
    async def set_vote(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return

        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument in ("on", "off"):
            await ctx.store.update_settings(message.chat.id, vote_skip=(argument == "on"))
            await message.reply_text(
                strings("settings.saved", name=strings("settings.name_votes"),
                        value=strings("common.on" if argument == "on" else "common.off"))
            )
            return

        if not argument.isdigit() or not 10 <= int(argument) <= 100:
            await message.reply_text(strings("settings.set_vote_usage"))
            return
        await ctx.store.update_settings(message.chat.id, vote_percent=int(argument))
        await message.reply_text(
            strings("settings.saved", name=strings("settings.name_percent"),
                    value=f"{argument}%")
        )

    @bot.on_message(filters.command("setsource") & filters.group)
    @guarded
    async def set_source(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument not in ("soundcloud", "radio"):
            await message.reply_text(strings("settings.set_source_usage"))
            return
        await ctx.store.update_settings(message.chat.id, source=argument)
        await message.reply_text(
            strings("settings.saved", name=strings("settings.name_source"),
                    value=strings(f"settings.source_{argument}"))
        )

    @bot.on_message(filters.command("setlang") & filters.group)
    @guarded
    async def set_lang(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return

        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument not in i18n.codes():
            await message.reply_text(
                strings("settings.set_lang_usage") + "\n" + " · ".join(
                    f"{code} ({i18n.name(code)})" for code in i18n.codes()
                )
            )
            return

        await ctx.store.update_settings(message.chat.id, language=argument)
        # الرسالة نفسها باللغة الجديدة، عشان يشوف التغيير على طول
        await message.reply_text(
            i18n.for_lang(argument)("settings.saved",
                                    name=i18n.for_lang(argument)("settings.name_language"),
                                    value=i18n.name(argument))
        )
