"""إعدادات الجروب: /settings و /setlang."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import Message

from helpers.decorators import guarded
from helpers import i18n
from helpers.context import Ctx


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
