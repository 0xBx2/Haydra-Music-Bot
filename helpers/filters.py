"""فلاتر على الرسايل، عشان الشروط تبقى في مكان واحد."""

from __future__ import annotations

from pyrogram.types import Message


def media_of(message: Message):
    """الملف المردود عليه لو فيه صوت/فيديو/مستند، وإلا None."""
    reply = message.reply_to_message
    if reply is None:
        return None
    return reply.audio or reply.voice or reply.document or reply.video_note
