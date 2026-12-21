"""بلاي ليست لكل جروب.

بنحفظ نسخة من التراكات نفسها (العنوان، اللينك، المدة)، مش بس أسماؤها،
عشان لما تحمّلها ترجع زي ما كانت. لو ملف ساوند كلاود اتمسح من التنزيلات،
الـ Player بينزّله تاني من اللينك المحفوظ.
"""

from __future__ import annotations

import logging

from pyrogram import Client, filters
from pyrogram.types import Message

from context import Ctx
from handlers import guarded

log = logging.getLogger(__name__)


def _argument(message: Message) -> str:
    return " ".join(message.command[1:]).strip()


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("saveplaylist") & filters.group)
    @guarded
    async def save(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return

        name = _argument(message)
        if not name:
            await message.reply_text(strings("pl.usage"))
            return

        queue = ctx.player.queue(message.chat.id)
        if queue.is_empty():
            await message.reply_text(strings("pl.empty"))
            return

        count = await ctx.store.save_playlist(message.chat.id, name, queue.tracks)
        await message.reply_text(strings("pl.saved", name=name, count=count))

    @bot.on_message(filters.command("playlists") & filters.group)
    @guarded
    async def list_playlists(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        playlists = await ctx.store.list_playlists(message.chat.id)
        if not playlists:
            await message.reply_text(strings("pl.none"))
            return
        lines = "\n".join(strings("pl.item", name=name, count=count)
                          for name, count in playlists)
        await message.reply_text(strings("pl.list", count=len(playlists), lines=lines))

    @bot.on_message(filters.command("loadplaylist") & filters.group)
    @guarded
    async def load(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return

        name = _argument(message)
        if not name:
            await message.reply_text(strings("pl.usage"))
            return

        tracks = await ctx.store.get_playlist(message.chat.id, name)
        if tracks is None:
            await message.reply_text(strings("pl.not_found", name=name))
            return

        queue = ctx.player.queue(message.chat.id)
        for track in tracks:
            queue.add(track)
        if queue.current() is None:
            await ctx.player.start_next(message.chat.id)
        await message.reply_text(strings("pl.loaded", name=name, count=len(tracks)))

    @bot.on_message(filters.command("delplaylist") & filters.group)
    @guarded
    async def delete(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return

        name = _argument(message)
        if not name:
            await message.reply_text(strings("pl.usage"))
            return

        if not await ctx.store.delete_playlist(message.chat.id, name):
            await message.reply_text(strings("pl.not_found", name=name))
            return
        await message.reply_text(strings("pl.deleted", name=name))
