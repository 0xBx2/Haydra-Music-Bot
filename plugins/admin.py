"""حدود التشغيل (للأدمنز): /setmax /setvote /setsource."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import Message

from helpers.decorators import guarded
from helpers.context import Ctx


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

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
        if argument not in ("soundcloud", "radio", "youtube"):
            await message.reply_text(strings("settings.set_source_usage"))
            return
        if argument == "youtube" and not ctx.config.yt_cookies_ready:
            await message.reply_text(strings("settings.set_source_no_cookies"))
            return
        await ctx.store.update_settings(message.chat.id, source=argument)
        await message.reply_text(
            strings("settings.saved", name=strings("settings.name_source"),
                    value=strings(f"settings.source_{argument}"))
        )
