"""التشغيل: /play (اسم أو لينك أو ملف)، اختيار نتيجة، والراديو."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message

from core import limits, ratelimit, sources
from core.sources import mmss, Track
from helpers.context import Ctx
from helpers.decorators import guarded
from helpers.filters import media_of
from helpers.i18n import Strings
from helpers._utils import keyboard


async def telegram_track(ctx: Ctx, reply: Message, limit: int, strings: Strings) -> Track:
    """ملف مبعوت في تليجرام: ننزّله ونشغّله من غير أي موقع."""
    media = media_of(reply)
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


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    @bot.on_message(filters.command(["play", "p"]) & filters.group)
    @guarded
    async def play(_, message: Message) -> None:
        chat_id = message.chat.id
        strings = await ctx.strings(chat_id)
        query = " ".join(message.command[1:]).strip()
        settings = await ctx.store.get_settings(chat_id)
        limit = int(settings["max_duration_min"]) * 60

        # 1) رد على ملف صوتي
        if not query and media_of(message):
            status = await message.reply_text(strings("play.file_downloading"))
            try:
                track = await telegram_track(ctx, message.reply_to_message, limit, strings)
            except sources.SourceError as exc:
                await status.edit_text(strings(exc.key, **exc.params))
                return
            track.requester_id = message.from_user.id
            track.requester_name = message.from_user.first_name
            await status.edit_text(strings("play.file_ready", title=track.title))
            position = await ctx.player.enqueue(chat_id, track)
            if position == 0:
                await message.reply_text(strings("play.already", title=track.title))
            elif position > 1:
                await message.reply_text(
                    strings("play.added", title=track.title, position=position)
                )
            return

        if not query:
            await message.reply_text(strings("play.empty_query"))
            return

        wait = ratelimit.check(message.from_user.id, chat_id)
        if wait:
            await message.reply_text(strings("play.slow_down", seconds=wait))
            return

        # 2) لينك أو مسار ملف
        if query.startswith(("http://", "https://")) or Path(query).is_file():
            status = await message.reply_text(strings("play.searching"))
            try:
                async with limits.download_slot():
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
            provider = "youtube" if settings["source"] == "youtube" else "soundcloud"
            candidates = await limits.run_download(sources.search, query, 5, provider)

        if not candidates:
            await status.edit_text(strings("play.no_results", query=query))
            return

        key = uuid.uuid4().hex[:8]
        ctx.remember(key, chat_id, candidates)
        labels = [f"{i + 1}. {c.title[:48]}" for i, c in enumerate(candidates)]
        await status.edit_text(strings("play.pick"),
                               reply_markup=keyboard("pick", key, labels))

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
            track = await limits.run_download(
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
        if position == 0:
            await query.message.reply_text(strings("play.already", title=track.title))
        elif position > 1:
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
                                 reply_markup=keyboard("station", "0", labels))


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


    @bot.on_message(filters.command(["play", "p"]) & filters.private)
    @guarded
    async def play_private(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        await message.reply_text(strings("play.private_only"))

    @bot.on_message(filters.command("song"))
    @guarded
    async def song(_, message: Message) -> None:
        """نزّل التراك وابعته ملف، بدل ما يتشغّل في الكول."""
        strings = await ctx.strings(message.chat.id)
        query = " ".join(message.command[1:]).strip()
        if not query:
            await message.reply_text(strings("song.usage"))
            return

        wait = ratelimit.check(message.from_user.id, message.chat.id)
        if wait:
            await message.reply_text(strings("play.slow_down", seconds=wait))
            return

        status = await message.reply_text(strings("play.searching"))
        try:
            candidates = await limits.run_download(sources.search, query, 3)
        except sources.SourceError as exc:
            await status.edit_text(strings(exc.key, **exc.params))
            return
        if not candidates:
            await status.edit_text(strings("play.no_results", query=query))
            return

        limit = int((await ctx.store.get_settings(message.chat.id))["max_duration_min"]) * 60
        await status.edit_text(strings("song.sending"))
        try:
            track = await limits.run_download(
                sources.resolve_candidate, candidates[0], limit, ctx.config.download_dir
            )
        except sources.SourceError as exc:
            await status.edit_text(strings("src.not_playable", reason=strings(exc.key, **exc.params)))
            return

        path = Path(track.target)
        max_bytes = ctx.config.telegram_max_mb * 1024 * 1024
        if path.is_file() and path.stat().st_size > max_bytes:
            await status.edit_text(strings("song.too_big",
                                           size=path.stat().st_size // (1024 * 1024),
                                           limit=ctx.config.telegram_max_mb))
            return

        try:
            await message.reply_document(str(path), caption=f"🎵 {track.title}")
            await status.delete()
        except Exception:
            await status.edit_text(strings("err.unknown", error="upload failed"))
