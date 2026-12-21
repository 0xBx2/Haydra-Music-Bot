"""أوامر التشغيل: play, skip, pause, resume, stop, queue, np, loop, shuffle,
clear, radio، والتصويت.

دي أكتر صفحة في البوت، وماشية بترتيب واحد:
  1. نجيب لغة الشات (كل النصوص بتيجي منها)
  2. نتأكد من الصلاحية (لو الأمر محتاج)
  3. نحوّل اللي المستخدم كتبه لـ Track
  4. نبعته للـ Player، وهو اللي بيتصرف في الطابور والفويس
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

import sources
from context import Ctx
from handlers import guarded
from i18n import Strings
from sources import Track, mmss

log = logging.getLogger(__name__)


def _media(message: Message):
    reply = message.reply_to_message
    if reply is None:
        return None
    return reply.audio or reply.voice or reply.document or reply.video_note


async def _telegram_track(ctx: Ctx, reply: Message, limit: int, strings: Strings) -> Track:
    """ملف مبعوت في تليجرام: ننزّله ونشغّله من غير أي موقع."""
    media = _media(reply)
    size = getattr(media, "file_size", 0) or 0
    max_bytes = ctx.config.telegram_max_mb * 1024 * 1024
    if size > max_bytes:
        raise sources.SourceError(
            "play.file_too_big",
            size=size // (1024 * 1024),
            limit=ctx.config.telegram_max_mb,
        )

    duration = int(getattr(media, "duration", 0) or 0)
    if duration and duration > limit:
        raise sources.SourceError("src.too_long", length=mmss(duration), limit=limit // 60)

    path = await reply.download(file_name=str(ctx.config.download_dir) + "/")
    title = (
        getattr(media, "title", None)
        or getattr(media, "file_name", None)
        or strings("play.telegram_title")
    )
    return Track(title=title, target=str(path), source="telegram", duration=duration)


def _keyboard(prefix: str, key: str, labels: list[str]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(label, callback_data=f"{prefix}:{key}:{index}")]
        for index, label in enumerate(labels)
    ]
    return InlineKeyboardMarkup(rows)


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    # ---------- /play ----------

    @bot.on_message(filters.command(["play", "p"]) & filters.group)
    @guarded
    async def play(_, message: Message) -> None:
        chat_id = message.chat.id
        strings = await ctx.strings(chat_id)
        query = " ".join(message.command[1:]).strip()
        settings = await ctx.store.get_settings(chat_id)
        limit = int(settings["max_duration_min"]) * 60

        # 1) رد على ملف صوتي
        if not query and _media(message):
            status = await message.reply_text(strings("play.file_downloading"))
            try:
                track = await _telegram_track(ctx, message.reply_to_message, limit, strings)
            except sources.SourceError as exc:
                await status.edit_text(strings(exc.key, **exc.params))
                return
            track.requester_id = message.from_user.id
            track.requester_name = message.from_user.first_name
            await status.edit_text(strings("play.file_ready", title=track.title))
            position = await ctx.player.enqueue(chat_id, track)
            if position > 1:
                await message.reply_text(
                    strings("play.added", title=track.title, position=position)
                )
            return

        if not query:
            await message.reply_text(strings("play.empty_query"))
            return

        # 2) لينك أو مسار ملف
        if query.startswith(("http://", "https://")) or Path(query).is_file():
            status = await message.reply_text(strings("play.searching"))
            try:
                track = await sources.resolve(query, ctx.config, limit)
            except sources.SourceError as exc:
                await status.edit_text(
                    strings("src.not_playable", reason=strings(exc.key, **exc.params))
                )
                return
            track.requester_id = message.from_user.id
            track.requester_name = message.from_user.first_name
            await status.edit_text(track.title)
            position = await ctx.player.enqueue(chat_id, track)
            if position > 1:
                await message.reply_text(
                    strings("play.added", title=track.title, position=position)
                )
            return

        # 3) اسم: بحث ونختار
        status = await message.reply_text(strings("play.searching"))
        if settings["source"] == "radio":
            candidates = sources.search_stations(query)
        else:
            candidates = await asyncio.to_thread(sources.search, query)

        if not candidates:
            await status.edit_text(strings("play.no_results", query=query))
            return

        key = uuid.uuid4().hex[:8]
        ctx.remember(key, chat_id, candidates)
        labels = [f"{i + 1}. {c.title[:48]}" for i, c in enumerate(candidates)]
        await status.edit_text(strings("play.pick"),
                               reply_markup=_keyboard("pick", key, labels))

    # ---------- اختيار نتيجة ----------

    @bot.on_callback_query(filters.regex(r"^pick:"))
    @guarded
    async def pick(_, query: CallbackQuery) -> None:
        _, key, index = query.data.split(":")
        chat_id = query.message.chat.id
        strings = await ctx.strings(chat_id)

        pending = ctx.pending.pop(key, None)
        if pending is None:
            await query.answer(strings("play.pick_gone"), show_alert=True)
            return

        candidate = pending.candidates[int(index)]
        await query.answer()
        await query.message.edit_text(strings("play.choosing", title=candidate.title))

        settings = await ctx.store.get_settings(pending.chat_id)
        limit = int(settings["max_duration_min"]) * 60
        try:
            track = await asyncio.to_thread(
                sources.resolve_candidate, candidate, limit, ctx.config.download_dir
            )
        except sources.SourceError as exc:
            await query.message.edit_text(
                strings("src.not_playable", reason=strings(exc.key, **exc.params))
            )
            return

        track.requester_id = query.from_user.id
        track.requester_name = query.from_user.first_name
        await query.message.edit_text(strings("play.chosen", title=track.title))
        position = await ctx.player.enqueue(pending.chat_id, track)
        if position > 1:
            await query.message.reply_text(
                strings("play.added", title=track.title, position=position)
            )

    # ---------- الراديو ----------

    @bot.on_message(filters.command("radio") & filters.group)
    @guarded
    async def radio(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        labels = [name for name, _ in sources.STATIONS]
        await message.reply_text(strings("radio.header"),
                                 reply_markup=_keyboard("station", "0", labels))

    @bot.on_callback_query(filters.regex(r"^station:"))
    @guarded
    async def station(_, query: CallbackQuery) -> None:
        _, _, index = query.data.split(":")
        strings = await ctx.strings(query.message.chat.id)
        name, url = sources.STATIONS[int(index)]
        await query.answer()
        track = sources.make_stream_track(url, title=name)
        track.requester_id = query.from_user.id
        track.requester_name = query.from_user.first_name
        await ctx.player.enqueue(query.message.chat.id, track)
        await query.message.edit_text(strings("radio.chosen", name=name))

    # ---------- التخطي ----------

    @bot.on_message(filters.command(["skip", "next"]) & filters.group)
    @guarded
    async def skip(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.skip(message.chat.id):
            await message.reply_text(strings("ctrl.nothing_playing"))
            return
        await message.reply_text(strings("ctrl.skipped"))

    # ---------- التصويت ----------

    @bot.on_message(filters.command(["voteskip", "vskip"]) & filters.group)
    @guarded
    async def voteskip(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        result = await ctx.player.vote_skip(message.chat.id, message.from_user.id)
        if result.status == "disabled":
            await message.reply_text(strings("vote.disabled"))
        elif result.status == "nothing":
            await message.reply_text(strings("ctrl.nothing_playing"))
        elif result.status == "already":
            await message.reply_text(strings("vote.already"))
        elif result.status == "passed":
            await message.reply_text(strings("vote.passed"))
            await ctx.player.skip(message.chat.id)
        else:
            await message.reply_text(
                strings("vote.added", count=result.count, needed=result.needed)
            )

    # ---------- التحكم ----------

    @bot.on_message(filters.command("pause") & filters.group)
    @guarded
    async def pause(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.pause(message.chat.id):
            await message.reply_text(strings("ctrl.nothing_playing"))
            return
        await message.reply_text(strings("ctrl.paused"))

    @bot.on_message(filters.command("resume") & filters.group)
    @guarded
    async def resume(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.resume(message.chat.id):
            await message.reply_text(strings("ctrl.nothing_playing"))
            return
        await message.reply_text(strings("ctrl.resumed"))

    @bot.on_message(filters.command(["stop", "end", "leave"]) & filters.group)
    @guarded
    async def stop(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        if not await ctx.player.stop(message.chat.id):
            await message.reply_text(strings("ctrl.not_in_call"))
            return
        await message.reply_text(strings("ctrl.stopped"))

    # ---------- الطابور والكارت ----------

    @bot.on_message(filters.command("queue") & filters.group)
    @guarded
    async def show_queue(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        queue = ctx.player.queue(message.chat.id)
        if queue.is_empty():
            await message.reply_text(strings("queue.empty"))
            return

        lines = [strings("queue.header", count=queue.total(),
                         loop=strings(f"ctrl.loop_{queue.loop}"))]
        current = queue.current()
        if current is not None:
            lines.append(strings("queue.now", title=current.title))

        upcoming = queue.upcoming(10)
        for index, track in enumerate(upcoming, start=1):
            lines.append(strings("queue.next", index=index, title=track.title,
                                 duration=mmss(track.duration)))

        rest = queue.total() - (1 if current else 0) - len(upcoming)
        if rest > 0:
            lines.append(strings("queue.more", count=rest))
        await message.reply_text("\n".join(lines))

    @bot.on_message(filters.command(["np", "now", "nowplaying"]) & filters.group)
    @guarded
    async def now_playing(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        track = await ctx.player.now_playing(message.chat.id)
        if track is None:
            await message.reply_text(strings("np.nothing"))
            return
        await ctx.player.send_card(message.chat.id, track, 0)

    # ---------- التكرار والخلط ----------

    @bot.on_message(filters.command("loop") & filters.group)
    @guarded
    async def loop(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument not in ("off", "one", "all"):
            await message.reply_text(strings("ctrl.loop_usage"))
            return
        ctx.player.queue(message.chat.id).loop = argument
        await message.reply_text(strings("ctrl.loop_set", mode=strings(f"ctrl.loop_{argument}")))

    @bot.on_message(filters.command("shuffle") & filters.group)
    @guarded
    async def shuffle(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        ctx.player.queue(message.chat.id).shuffle()
        await message.reply_text(strings("ctrl.shuffled"))

    @bot.on_message(filters.command("clear") & filters.group)
    @guarded
    async def clear(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return
        removed = ctx.player.queue(message.chat.id).clear()
        await ctx.voice.leave(message.chat.id)
        await message.reply_text(strings("ctrl.cleared", count=removed))

    # ---------- في الخاص ----------

    @bot.on_message(filters.command(["play", "p"]) & filters.private)
    @guarded
    async def play_private(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        await message.reply_text(strings("play.private_only"))
