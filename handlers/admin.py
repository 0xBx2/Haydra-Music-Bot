"""أوامر المالك والسودو.

السودو = ناس المالك وثق فيهم: بيستخدموا أوامر المالك من أي جروب، من غير
ما يبقوا أدمنز فيه. /addsudo و /delsudo للمالك بس، عشان السودو مايعملوش
سودو تانيين من غير علمه.
"""

from __future__ import annotations

import logging
import time

from pyrogram import Client, filters
from pyrogram.types import Message

from context import Ctx
from handlers import guarded
from i18n import Strings

log = logging.getLogger(__name__)


def _uptime(seconds: float, strings: Strings) -> str:
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, _ = divmod(rest, 60)
    if hours:
        return strings("admin.uptime_hours", hours=hours, minutes=minutes)
    return strings("admin.uptime_minutes", minutes=minutes)


def _memory(strings: Strings) -> str:
    """الذاكرة المستخدمة من /proc، من غير أي مكتبة زيادة."""
    try:
        with open("/proc/self/status", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return strings("admin.memory_mb", value=int(line.split()[1]) // 1024)
    except OSError:
        pass
    return strings("common.unknown_duration")


def _target(message: Message) -> tuple[int, str] | None:
    """الشخص المقصود: بالرد عليه، أو بالرقم في الأمر."""
    reply = message.reply_to_message
    if reply is not None and reply.from_user is not None:
        return reply.from_user.id, reply.from_user.first_name
    if len(message.command) > 1 and message.command[1].lstrip("-").isdigit():
        user_id = int(message.command[1])
        return user_id, str(user_id)
    return None


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("addsudo"))
    @guarded
    async def add_sudo(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not ctx.perms.is_owner(message.from_user.id):
            await message.reply_text(strings("perm.owner_only"))
            return

        target = _target(message)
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

        target = _target(message)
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

    @bot.on_message(filters.command("stats"))
    @guarded
    async def stats(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.is_sudo(message.from_user.id):
            await message.reply_text(strings("perm.sudo_only"))
            return
        counts = await ctx.store.counts()
        await message.reply_text(
            strings(
                "admin.stats",
                uptime=_uptime(time.time() - ctx.started_at, strings),
                chats=counts["chats"],
                playing=ctx.player.playing_count(),
                database=ctx.store.backend(),
                memory=_memory(strings),
            )
        )
