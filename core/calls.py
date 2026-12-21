"""كل حاجة بتلمس الفويس شات موجودة هنا.

حاجتين تستاهل تعرفهم:

  * حساب البوت نفسه مش بيدخل فويس شات. الحساب المساعد (userbot) هو اللي
    بيدخل، و py-tgcalls هو اللي بيحرّكه.
  * py-tgcalls مش بيفك الصوت لوحده. بيشغّل ffmpeg على اللي بتديهوله
    (ملف أو URL)، ويحوّل الناتج لصوت WebRTC، ويبعته في الكول.

يعني: البوت بيتكلم في الشات، والمساعد + py-tgcalls بيعملوا الصوت.
"""

from __future__ import annotations

import logging

from pyrogram import Client
from pytgcalls import PyTgCalls, filters
from pytgcalls.exceptions import NoActiveGroupCall, NotInCallError
from pytgcalls.types import MediaStream, StreamEnded

from helpers.i18n import LocalizedError

log = logging.getLogger(__name__)


class VoiceChatError(LocalizedError):
    """حاجة في الفويس شات وقفتنا — بمفتاح ترجمة، مش نص جاهز."""


class VoiceChat:
    def __init__(self, assistant: Client) -> None:
        self._call = PyTgCalls(assistant)
        self._on_finished = None  # async callable(chat_id)، بيحطها player
        self._call.on_update(filters.stream_end)(self._stream_ended)

    async def start(self) -> None:
        await self._call.start()
        log.info("py-tgcalls is up on the assistant account")

    def on_finished(self, callback) -> None:
        self._on_finished = callback

    async def play(self, chat_id: int, target: str) -> None:
        """ادخل الفويس شات لو مش جواه، وابدأ بث التراك."""
        try:
            await self._call.play(chat_id, MediaStream(target))
        except NoActiveGroupCall as exc:
            raise VoiceChatError("err.voice.no_call") from exc
        except NotInCallError as exc:
            raise VoiceChatError("err.voice.cannot_join") from exc

    async def pause(self, chat_id: int) -> bool:
        try:
            return await self._call.pause(chat_id)
        except NotInCallError:
            return False

    async def resume(self, chat_id: int) -> bool:
        try:
            return await self._call.resume(chat_id)
        except NotInCallError:
            return False

    async def volume(self, chat_id: int, level: int) -> bool:
        """مستوى الصوت من 1 لـ 200. بيرمي لو مش في كول."""
        try:
            await self._call.change_volume_call(chat_id, level)
            return True
        except NotInCallError:
            return False

    async def mute(self, chat_id: int) -> bool:
        try:
            return await self._call.mute(chat_id)
        except NotInCallError:
            return False

    async def unmute(self, chat_id: int) -> bool:
        try:
            return await self._call.unmute(chat_id)
        except NotInCallError:
            return False

    @property
    def ping(self) -> int:
        """زمن الرحلة بالمللي ثانية من py-tgcalls نفسه."""
        try:
            return int(self._call.ping)
        except Exception:
            return 0

    async def leave(self, chat_id: int) -> bool:
        """اطلع من الكول. True لو كنا جواه فعلاً."""
        try:
            await self._call.leave_call(chat_id)
            return True
        except NotInCallError:
            return False

    async def is_connected(self, chat_id: int) -> bool:
        return chat_id in await self._call.calls

    async def participant_count(self, chat_id: int) -> int:
        """عدد اللي في الفويس شات، للتصويت."""
        try:
            people = await self._call.get_participants(chat_id)
        except Exception:
            return 0
        return len(people) if people else 0

    async def _stream_ended(self, client, update: StreamEnded) -> None:
        # بنتفاعل لما الصوت يخلص بس، مش الفيديو.
        if not update.stream_type & StreamEnded.Type.AUDIO:
            return
        log.info("stream ended in %s", update.chat_id)
        if self._on_finished is not None:
            await self._on_finished(update.chat_id)
