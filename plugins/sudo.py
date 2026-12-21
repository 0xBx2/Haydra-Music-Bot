"""السودو: /addsudo /delsudo /sudoers (للمالك)."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import Message

from helpers.decorators import guarded
from helpers._utils import target_of
from helpers.context import Ctx


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("addsudo"))
    @guarded
    async def add_sudo(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not ctx.perms.is_owner(message.from_user.id):
            await message.reply_text(strings("perm.owner_only"))
            return

        target = target_of(message)
        if target is None:
            await message.reply_text(strings("admin.sudo_usage"))
            return

        user_id, name = target
        await ctx.store.add_sudo(user_id, name)
        await message.reply_text(strings("admin.sudo_added", name=name))


    @bot.on_message(filters.command("delsudo"))
    @guarded
    async def del_sudo(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not ctx.perms.is_owner(message.from_user.id):
            await message.reply_text(strings("perm.owner_only"))
            return

        target = target_of(message)
        if target is None:
            await message.reply_text(strings("admin.sudo_usage"))
            return

        user_id, name = target
        if not await ctx.store.remove_sudo(user_id):
            await message.reply_text(strings("admin.sudo_missing"))
            return
        await message.reply_text(strings("admin.sudo_removed", name=name))


    @bot.on_message(filters.command("sudoers"))
    @guarded
    async def list_sudo(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.is_sudo(message.from_user.id):
            await message.reply_text(strings("perm.sudo_only"))
            return
        people = await ctx.store.list_sudo()
        if not people:
            await message.reply_text(strings("admin.sudo_missing"))
            return
        lines = "\n".join(
            strings("common.bullet_line", name=name or uid, uid=uid)
            for uid, name in people.items()
        )
        await message.reply_text(strings("admin.sudo_list", count=len(people), lines=lines))
