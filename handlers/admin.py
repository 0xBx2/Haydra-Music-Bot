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

import texts
from context import Ctx
from handlers import guarded

log = logging.getLogger(__name__)


def _uptime(seconds: float) -> str:
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, _ = divmod(rest, 60)
    if hours:
        return f"{hours} ساعة و {minutes} دقيقة"
    return f"{minutes} دقيقة"


def _memory_mb() -> str:
    """الذاكرة المستخدمة من /proc، من غير أي مكتبة زيادة."""
    try:
        with open("/proc/self/status", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return f"{int(line.split()[1]) // 1024} ميجا"
    except OSError:
        pass
    return "؟"


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command("addsudo"))
    @guarded
    async def add_sudo(_, message: Message) -> None:
        if not ctx.perms.is_owner(message.from_user.id):
            await message.reply_text(texts.OWNER_ONLY)
            return

        reply = message.reply_to_message
        if reply is not None and reply.from_user is not None:
            user_id = reply.from_user.id
            name = reply.from_user.first_name
        elif len(message.command) > 1 and message.command[1].lstrip("-").isdigit():
            user_id = int(message.command[1])
            name = str(user_id)
        else:
            await message.reply_text(texts.SUDO_USAGE)
            return

        await ctx.store.add_sudo(user_id, name)
        await message.reply_text(texts.SUDO_ADDED.format(name=name))

    @bot.on_message(filters.command("delsudo"))
    @guarded
    async def del_sudo(_, message: Message) -> None:
        if not ctx.perms.is_owner(message.from_user.id):
            await message.reply_text(texts.OWNER_ONLY)
            return

        reply = message.reply_to_message
        if reply is not None and reply.from_user is not None:
            user_id = reply.from_user.id
            name = reply.from_user.first_name
        elif len(message.command) > 1 and message.command[1].lstrip("-").isdigit():
            user_id = int(message.command[1])
            name = str(user_id)
        else:
            await message.reply_text(texts.SUDO_USAGE)
            return

        if not await ctx.store.remove_sudo(user_id):
            await message.reply_text(texts.SUDO_MISSING)
            return
        await message.reply_text(texts.SUDO_REMOVED.format(name=name))

    @bot.on_message(filters.command("sudoers"))
    @guarded
    async def list_sudo(_, message: Message) -> None:
        if not await ctx.perms.is_sudo(message.from_user.id):
            await message.reply_text(texts.SUDO_ONLY)
            return
        people = await ctx.store.list_sudo()
        if not people:
            await message.reply_text(texts.SUDO_MISSING)
            return
        lines = "\n".join(f"• {name or uid} ({uid})" for uid, name in people.items())
        await message.reply_text(texts.SUDO_LIST.format(count=len(people), lines=lines))

    @bot.on_message(filters.command("stats"))
    @guarded
    async def stats(_, message: Message) -> None:
        if not await ctx.perms.is_sudo(message.from_user.id):
            await message.reply_text(texts.SUDO_ONLY)
            return
        counts = await ctx.store.counts()
        await message.reply_text(
            texts.STATS.format(
                uptime=_uptime(time.time() - ctx.started_at),
                chats=counts["chats"],
                playing=ctx.player.playing_count(),
                database=ctx.store.backend(),
                memory=_memory_mb(),
            )
        )
