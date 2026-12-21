"""أوامر صغيرة: /ping و /active و /reload و /volume و /mute و /unmute."""

from __future__ import annotations

import importlib
import logging

from pyrogram import Client, filters
from pyrogram.types import Message

from helpers.context import Ctx
from helpers.decorators import guarded

log = logging.getLogger(__name__)


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("ping"))
    @guarded
    async def ping(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        await message.reply_text(strings("ping.result", ms=ctx.player.ping()))

    @bot.on_message(filters.command("active"))
    @guarded
    async def active(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        playing = ctx.player.active()
        if not playing:
            await message.reply_text(strings("active.none"))
            return
        lines = [strings("active.header", count=len(playing))]
        for chat_id, title in playing[:20]:
            lines.append(strings("active.item", chat=chat_id, title=title))
        await message.reply_text("\n".join(lines))

    @bot.on_message(filters.command("volume") & filters.group)
    @guarded
    async def volume(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        argument = message.command[1] if len(message.command) > 1 else ""
        if not argument.isdigit() or not 1 <= int(argument) <= 200:
            await message.reply_text(strings("ctl.volume_usage"))
            return
        level = int(argument)
        if not await ctx.player.volume(message.chat.id, level):
            await message.reply_text(strings("ctrl.not_in_call"))
            return
        await message.reply_text(strings("ctl.volume_set", volume=level))

    @bot.on_message(filters.command("mute") & filters.group)
    @guarded
    async def mute(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.mute(message.chat.id):
            await message.reply_text(strings("ctrl.not_in_call"))
            return
        await message.reply_text(strings("ctl.muted"))

    @bot.on_message(filters.command("unmute") & filters.group)
    @guarded
    async def unmute(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.unmute(message.chat.id):
            await message.reply_text(strings("ctrl.not_in_call"))
            return
        await message.reply_text(strings("ctl.unmuted"))

    @bot.on_message(filters.command("reload"))
    @guarded
    async def reload_plugins(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.is_sudo(message.from_user.id):
            await message.reply_text(strings("perm.sudo_only"))
            return

        import plugins

        reloaded, failed = [], []
        for name in plugins.ORDER:
            module = getattr(plugins, name, None)
            if module is None:
                continue
            try:
                importlib.reload(module)
                reloaded.append(name)
            except Exception:
                log.exception("reload %s failed", name)
                failed.append(name)
        await message.reply_text(
            strings("reload.done", count=len(reloaded), failed=", ".join(failed) or "—")
        )
