"""أوامر صغيرة: /ping و /active و /reload و /volume و /mute و /unmute."""

from __future__ import annotations

import importlib
import logging
import time
from pathlib import Path

from pyrogram import Client, filters
from pyrogram.types import Message

from core import sources
from helpers.context import Ctx
from helpers.decorators import guarded

COOKIE_MIN_FIELDS = 7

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

    # ---------- كوكيز يوتيوب عن طريق الشات ----------

    def _parse_cookies(path: Path) -> tuple[int, int]:
        """عدد الكوكيز وعدد كوكيز يوتيوب. بيرمي ValueError لو الملف مش Netscape."""
        total = youtube = 0
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) < COOKIE_MIN_FIELDS:
                continue
            total += 1
            if "youtube.com" in fields[0] or "google.com" in fields[0]:
                youtube += 1
        if total == 0:
            raise ValueError("no cookie lines")
        return total, youtube

    @bot.on_message(filters.command("cookies"))
    @guarded
    async def cookies(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.is_sudo(message.from_user.id):
            await message.reply_text(strings("perm.sudo_only"))
            return

        target = ctx.config.yt_cookies
        reply = message.reply_to_message
        document = getattr(reply, "document", None) if reply is not None else None

        if document is None:
            state = strings("cookies.state_found") if target.is_file() \
                else strings("cookies.state_missing")
            entries = 0
            age = "—"
            if target.is_file():
                try:
                    entries, _ = _parse_cookies(target)
                except ValueError:
                    entries = 0
                age = time.strftime("%Y-%m-%d %H:%M", time.localtime(target.stat().st_mtime))
            await message.reply_text(strings("cookies.status", state=state, path=str(target),
                                             age=age, entries=entries))
            return

        if document.file_size and document.file_size > 2 * 1024 * 1024:
            await message.reply_text(strings("cookies.bad"))
            return

        incoming = Path(str(ctx.config.download_dir) + "/") / "cookies-upload.txt"
        await reply.download(file_name=str(incoming))
        try:
            total, youtube = _parse_cookies(incoming)
        except (ValueError, OSError):
            incoming.unlink(missing_ok=True)
            await message.reply_text(strings("cookies.bad"))
            return

        target.parent.mkdir(parents=True, exist_ok=True)
        incoming.replace(target)
        target.chmod(0o600)
        sources.configure_cookies(target)
        log.info("youtube cookies replaced from chat (%s entries)", total)
        await message.reply_text(strings("cookies.saved", count=total, youtube=youtube))
