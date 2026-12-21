"""أوامر التشغيل: play, skip, pause, resume, stop, queue, np, loop, shuffle,
clear, radio، والتصويت.

دي أكتر صفحة في البوت، وماشية بترتيب واحد:
  1. نتأكد من الصلاحية (لو الأمر محتاج)
  2. نحوّل اللي المستخدم كتبه لـ Track
  3. نبعته للـ Player، وهو اللي بيتصرف في الطابور والفويس
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

import sources
import texts
from context import Ctx
from handlers import guarded
from sources import Track, mmss

log = logging.getLogger(__name__)


def _media(message: Message):
    reply = message.reply_to_message
    if reply is None:
        return None
    return reply.audio or reply.voice or reply.document or reply.video_note


async def _telegram_track(ctx: Ctx, reply: Message, limit: int) -> Track:
    """ملف مبعوت في تليجرام: ننزّله ونشغّله من غير أي موقع."""
    media = _media(reply)
    size = getattr(media, "file_size", 0) or 0
    max_bytes = ctx.config.telegram_max_mb * 1024 * 1024
    if size > max_bytes:
        raise sources.SourceError(
            texts.FILE_TOO_BIG.format(size=size // (1024 * 1024), limit=ctx.config.telegram_max_mb)
        )

    duration = int(getattr(media, "duration", 0) or 0)
    if duration and duration > limit:
        raise sources.SourceError(
            texts.TOO_LONG.format(length=mmss(duration), limit=limit // 60)
        )

    path = await reply.download(file_name=str(ctx.config.download_dir) + "/")
    title = (
        getattr(media, "title", None)
        or getattr(media, "file_name", None)
        or "ملف تليجرام"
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
        query = " ".join(message.command[1:]).strip()
        settings = await ctx.store.get_settings(chat_id)
        limit = int(settings["max_duration_min"]) * 60

        # 1) رد على ملف صوتي
        if not query and _media(message):
            status = await message.reply_text(texts.FILE_DOWNLOADING)
            try:
                track = await _telegram_track(ctx, message.reply_to_message, limit)
            except sources.SourceError as exc:
                await status.edit_text(str(exc))
                return
            track.requester_id = message.from_user.id
            track.requester_name = message.from_user.first_name
            await status.edit_text(texts.FILE_READY.format(title=track.title))
            position = await ctx.player.enqueue(chat_id, track)
            if position > 1:
                await message.reply_text(
                    texts.ADDED_TO_QUEUE.format(title=track.title, position=position)
                )
            return

        if not query:
            await message.reply_text(texts.EMPTY_QUERY)
            return

        # 2) لينك أو مسار ملف
        if query.startswith(("http://", "https://")) or Path(query).is_file():
            status = await message.reply_text(texts.SEARCHING)
            try:
                track = await sources.resolve(query, ctx.config, limit)
            except sources.SourceError as exc:
                await status.edit_text(texts.NOT_PLAYABLE.format(reason=str(exc)))
                return
            track.requester_id = message.from_user.id
            track.requester_name = message.from_user.first_name
            await status.edit_text(track.title)
            position = await ctx.player.enqueue(chat_id, track)
            if position > 1:
                await message.reply_text(
                    texts.ADDED_TO_QUEUE.format(title=track.title, position=position)
                )
            return

        # 3) اسم: بحث ونختار
        status = await message.reply_text(texts.SEARCHING)
        if settings["source"] == "radio":
            candidates = sources.search_stations(query)
        else:
            candidates = await asyncio.to_thread(sources.search, query)

        if not candidates:
            await status.edit_text(texts.NO_RESULTS.format(query=query))
            return

        key = uuid.uuid4().hex[:8]
        ctx.remember(key, chat_id, candidates)
        labels = [f"{i + 1}. {c.title[:48]}" for i, c in enumerate(candidates)]
        await status.edit_text(texts.PICK_ONE, reply_markup=_keyboard("pick", key, labels))

    # ---------- اختيار نتيجة ----------

    @bot.on_callback_query(filters.regex(r"^pick:"))
    @guarded
    async def pick(_, query: CallbackQuery) -> None:
        _, key, index = query.data.split(":")
        pending = ctx.pending.pop(key, None)
        if pending is None:
            await query.answer(texts.PICK_GONE, show_alert=True)
            return

        candidate = pending.candidates[int(index)]
        await query.answer()
        await query.message.edit_text(f"⏳ {candidate.title}")

        settings = await ctx.store.get_settings(pending.chat_id)
        limit = int(settings["max_duration_min"]) * 60
        try:
            track = await asyncio.to_thread(
                sources.resolve_candidate, candidate, limit, ctx.config.download_dir
            )
        except sources.SourceError as exc:
            await query.message.edit_text(texts.NOT_PLAYABLE.format(reason=str(exc)))
            return

        track.requester_id = query.from_user.id
        track.requester_name = query.from_user.first_name
        await query.message.edit_text(f"✅ {track.title}")
        position = await ctx.player.enqueue(pending.chat_id, track)
        if position > 1:
            await query.message.reply_text(
                texts.ADDED_TO_QUEUE.format(title=track.title, position=position)
            )

    # ---------- الراديو ----------

    @bot.on_message(filters.command("radio") & filters.group)
    @guarded
    async def radio(_, message: Message) -> None:
        labels = [name for name, _ in sources.STATIONS]
        keyboard = _keyboard("station", "0", labels)
        await message.reply_text(texts.RADIO_HEADER, reply_markup=keyboard)

    @bot.on_callback_query(filters.regex(r"^station:"))
    @guarded
    async def station(_, query: CallbackQuery) -> None:
        _, _, index = query.data.split(":")
        name, url = sources.STATIONS[int(index)]
        await query.answer()
        track = sources.make_stream_track(url, title=name)
        track.requester_id = query.from_user.id
        track.requester_name = query.from_user.first_name
        await ctx.player.enqueue(query.message.chat.id, track)
        await query.message.edit_text(f"📻 {name}")

    # ---------- التخطي ----------

    @bot.on_message(filters.command(["skip", "next"]) & filters.group)
    @guarded
    async def skip(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        if not await ctx.player.skip(message.chat.id):
            await message.reply_text(texts.NOTHING_PLAYING)
            return
        await message.reply_text(texts.SKIPPED)

    # ---------- التصويت ----------

    @bot.on_message(filters.command(["voteskip", "vskip"]) & filters.group)
    @guarded
    async def voteskip(_, message: Message) -> None:
        result = await ctx.player.vote_skip(message.chat.id, message.from_user.id)
        if result.status == "disabled":
            await message.reply_text(texts.VOTE_DISABLED)
        elif result.status == "nothing":
            await message.reply_text(texts.NOTHING_PLAYING)
        elif result.status == "already":
            await message.reply_text(texts.VOTE_ALREADY)
        elif result.status == "passed":
            await message.reply_text(texts.VOTE_PASSED)
            await ctx.player.skip(message.chat.id)
        else:
            await message.reply_text(
                texts.VOTE_ADDED.format(count=result.count, needed=result.needed)
            )

    # ---------- التحكم ----------

    @bot.on_message(filters.command("pause") & filters.group)
    @guarded
    async def pause(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        if not await ctx.player.pause(message.chat.id):
            await message.reply_text(texts.NOTHING_PLAYING)
            return
        await message.reply_text(texts.PAUSED)

    @bot.on_message(filters.command("resume") & filters.group)
    @guarded
    async def resume(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        if not await ctx.player.resume(message.chat.id):
            await message.reply_text(texts.NOTHING_PLAYING)
            return
        await message.reply_text(texts.RESUMED)

    @bot.on_message(filters.command(["stop", "end", "leave"]) & filters.group)
    @guarded
    async def stop(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        if not await ctx.player.stop(message.chat.id):
            await message.reply_text(texts.NOT_IN_CALL)
            return
        await message.reply_text(texts.STOPPED)

    # ---------- الطابور والكارت ----------

    @bot.on_message(filters.command("queue") & filters.group)
    @guarded
    async def show_queue(_, message: Message) -> None:
        queue = ctx.player.queue(message.chat.id)
        if queue.is_empty():
            await message.reply_text(texts.QUEUE_EMPTY)
            return

        lines = [texts.QUEUE_HEADER.format(
            count=queue.total(), loop=texts.LOOP_NAMES.get(queue.loop, "مقفول"))]
        current = queue.current()
        if current is not None:
            lines.append(texts.QUEUE_NOW.format(title=current.title))

        upcoming = queue.upcoming(10)
        for index, track in enumerate(upcoming, start=1):
            lines.append(texts.QUEUE_NEXT.format(
                index=index, title=track.title, duration=mmss(track.duration)))

        rest = queue.total() - (1 if current else 0) - len(upcoming)
        if rest > 0:
            lines.append(texts.QUEUE_MORE.format(count=rest))
        await message.reply_text("\n".join(lines))

    @bot.on_message(filters.command(["np", "now", "nowplaying"]) & filters.group)
    @guarded
    async def now_playing(_, message: Message) -> None:
        track = await ctx.player.now_playing(message.chat.id)
        if track is None:
            await message.reply_text(texts.NOW_NOTHING)
            return
        await ctx.player.send_card(message.chat.id, track, 0)

    # ---------- التكرار والخلط ----------

    @bot.on_message(filters.command("loop") & filters.group)
    @guarded
    async def loop(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument not in texts.LOOP_NAMES:
            await message.reply_text(texts.LOOP_USAGE)
            return
        ctx.player.queue(message.chat.id).loop = argument
        await message.reply_text(texts.LOOP_SET.format(mode=texts.LOOP_NAMES[argument]))

    @bot.on_message(filters.command("shuffle") & filters.group)
    @guarded
    async def shuffle(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        ctx.player.queue(message.chat.id).shuffle()
        await message.reply_text(texts.SHUFFLED)

    @bot.on_message(filters.command("clear") & filters.group)
    @guarded
    async def clear(_, message: Message) -> None:
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(texts.ADMINS_ONLY)
            return
        removed = ctx.player.queue(message.chat.id).clear()
        await ctx.voice.leave(message.chat.id)
        await message.reply_text(texts.CLEARED.format(count=removed))

    # ---------- في الخاص ----------

    @bot.on_message(filters.command(["play", "p"]) & filters.private)
    @guarded
    async def play_private(_, message: Message) -> None:
        await message.reply_text(texts.PRIVATE_ONLY_GROUP)
