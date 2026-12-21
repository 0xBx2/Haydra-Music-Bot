"""إعدادات الجروب: /settings و /setlang."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message

from helpers import i18n
from helpers.context import Ctx
from helpers.decorators import guarded
from helpers.ui import SETTINGS, settings_keyboard


def register(ctx: Ctx) -> None:
    bot: Client = ctx.bot

    async def _menu(chat_id: int, strings):
        settings = await ctx.store.get_settings(chat_id)
        chat = await ctx.store.get_chat(chat_id)
        body = strings(
            "settings.menu_body",
            max_duration=settings["max_duration_min"],
            vote=strings("common.on") if settings["vote_skip"] else strings("common.off"),
            percent=settings["vote_percent"],
            source=strings(f"settings.source_{settings['source']}"),
            language=i18n.name(settings["language"]),
            plays=chat.get("plays", 0),
        )
        return strings("settings.menu_title") + "\n\n" + body, settings_keyboard(strings, settings)

    @bot.on_message(filters.command(["settings", "setting"]) & filters.group)
    @guarded
    async def show_settings(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        text, keyboard = await _menu(message.chat.id, strings)
        await message.reply_text(text, reply_markup=keyboard)

    @bot.on_callback_query(filters.regex(rf"^{SETTINGS}:"))
    @guarded
    async def settings_button(_, query: CallbackQuery) -> None:
        chat_id = query.message.chat.id
        strings = await ctx.strings(chat_id)
        action = query.data.split(":", 1)[1]

        if action == "close":
            await query.answer()
            await query.message.delete()
            return

        if not await ctx.perms.can_control(chat_id, query.from_user.id):
            await query.answer(strings("settings.admin_only_buttons"), show_alert=True)
            return

        settings = await ctx.store.get_settings(chat_id)
        if action == "vote":
            await ctx.store.update_settings(chat_id, vote_skip=not settings["vote_skip"])
        elif action == "source":
            order = ("soundcloud", "youtube", "radio")
            if settings["source"] == "youtube" and not ctx.config.yt_cookies_ready:
                order = ("soundcloud", "radio")
            nxt = order[(order.index(settings["source"]) + 1) % len(order)] \
                if settings["source"] in order else order[0]
            if nxt == "youtube" and not ctx.config.yt_cookies_ready:
                nxt = "soundcloud"
            await ctx.store.update_settings(chat_id, source=nxt)
        elif action == "cleanmode":
            await ctx.store.update_settings(
                chat_id, cleanmode=not settings.get("cleanmode", False)
            )
        elif action == "autoleave":
            await ctx.store.update_settings(
                chat_id, autoleave=not settings.get("autoleave", True)
            )
        elif action == "lang":
            order = i18n.codes()
            current = i18n.normalise(settings["language"])
            nxt = order[(order.index(current) + 1) % len(order)]
            await ctx.store.update_settings(chat_id, language=nxt)
        else:
            await query.answer(strings("ctl.card_gone"), show_alert=True)
            return

        await query.answer(strings("settings.toggled", name="✓", value="✓"))
        text, keyboard = await _menu(chat_id, strings)
        await query.message.edit_text(text, reply_markup=keyboard)

    @bot.on_message(filters.command("setlang") & filters.group)
    @guarded
    async def set_lang(_, message: Message) -> None:
        strings = await ctx.strings(message.chat.id)
        if not await ctx.perms.can_control(message.chat.id, message.from_user.id):
            await message.reply_text(strings("perm.admins_only"))
            return

        argument = (message.command[1].lower() if len(message.command) > 1 else "")
        if argument not in i18n.codes():
            await message.reply_text(
                strings("settings.set_lang_usage") + "\n" + " · ".join(
                    f"{code} ({i18n.name(code)})" for code in i18n.codes()
                )
            )
            return

        await ctx.store.update_settings(message.chat.id, language=argument)
        # الرسالة نفسها باللغة الجديدة، عشان يشوف التغيير على طول
        await message.reply_text(
            i18n.for_lang(argument)("settings.saved",
                                    name=i18n.for_lang(argument)("settings.name_language"),
                                    value=i18n.name(argument))
        )
