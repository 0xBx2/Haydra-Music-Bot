"""المايسترو: الطابور + الفويس شات + الكارت.

كل أوامر التشغيل بتعدي من هنا، عشان يبقى فيه مكان واحد بس بيعرف:
  * إيه اللي بيتشغّل دلوقتي
  * مين اللي بعده
  * إمتى نطلع من الفويس شات

قفل (lock) لكل جروب عشان لو اتنين عملوا تخطي في نفس اللحظة، مايتشغّلش
تراكين فوق بعض.

اللغة بتتجاب من إعدادات الشات، فكل جروب بيشوف الرسايل بلغته.
"""

from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import dataclass
from pathlib import Path

from pyrogram import Client

from helpers import i18n
from core import limits, sources
from core.calls import VoiceChat, VoiceChatError
from config import Config
from helpers.i18n import Strings
from core.playqueue import ChatQueue, Queues
from core.sources import Track, mmss
from core.storage import Storage
from helpers.thumbs import Thumbnails
from helpers.ui import controls_keyboard

log = logging.getLogger(__name__)

MAX_FAILED = 3  # تراكات تفشل ورا بعض قبل ما نسيب الطابور


@dataclass
class VoteResult:
    status: str  # added | already | disabled | nothing | passed
    count: int = 0
    needed: int = 0


class Player:
    def __init__(self, bot: Client, voice: VoiceChat, store: Storage,
                 thumbs: Thumbnails, config: Config) -> None:
        self._bot = bot
        self._voice = voice
        self._store = store
        self._thumbs = thumbs
        self._config = config
        self._queues = Queues()
        self._locks: dict[int, asyncio.Lock] = {}
        self._failed: dict[int, int] = {}  # تراكات فشلت ورا بعض في الجروب

    # ---------- أدوات صغيرة ----------

    def queue(self, chat_id: int) -> ChatQueue:
        return self._queues.get(chat_id)

    def _lock(self, chat_id: int) -> asyncio.Lock:
        return self._locks.setdefault(chat_id, asyncio.Lock())

    async def strings(self, chat_id: int) -> Strings:
        settings = await self._store.get_settings(chat_id)
        return i18n.for_lang(settings.get("language"))

    async def _say(self, chat_id: int, text: str) -> None:
        try:
            await self._bot.send_message(chat_id, text)
        except Exception:
            log.exception("could not send a message to %s", chat_id)

    # ---------- الإضافة والتشغيل ----------

    async def enqueue(self, chat_id: int, track: Track) -> int:
        """ضيف تراك، وابدأ التشغيل لو مفيش حاجة شغالة.

        بيرجّع المكان: 1 يعني بدأ دلوقتي، وأكبر من 1 يعني مستني دوره،
        و0 يعني التراك ده موجود في الطابور خلاص ومضفناهوش تاني.
        """
        # القفل هنا مش تزيّد: من غيره اتنين /play في نفس اللحظة على طابور
        # فاضي كانوا ممكن يعدّوا الاتنين من -1 لـ 0، فيتراك يتشغّل والتاني
        # يتخطى من غير ما حد يشوفه.
        async with self._lock(chat_id):
            queue = self.queue(chat_id)
            if queue.position_of(track) is not None:
                return 0
            position = queue.add(track)
            if queue.current() is None or not await self._voice.is_connected(chat_id):
                await self._start_next_locked(chat_id)
            return position

    async def start_next(self, chat_id: int) -> None:
        """شغّل اللي المفروض يتشغّل دلوقتي (من غير ما تقدّم الطابور)."""
        async with self._lock(chat_id):
            await self._start_next_locked(chat_id)

    async def _start_next_locked(self, chat_id: int) -> None:
        """نفس start_next، بس اللي بينادي ماسك القفل خلاص."""
        queue = self.queue(chat_id)
        track = queue.current()
        if track is None:
            # أول تراك: نقدّم من -1 لـ 0
            track = queue.advance(finished=False)
        if track is None:
            return
        await self._play(chat_id, track)

    async def _play(self, chat_id: int, track: Track) -> None:
        strings = await self.strings(chat_id)
        settings = await self._store.get_settings(chat_id)
        limit = int(settings["max_duration_min"]) * 60

        track = await self._refresh_if_needed(chat_id, track, limit, strings)
        if track is None:
            return

        try:
            await self._voice.play(chat_id, track.target)
        except VoiceChatError as exc:
            await self._say(chat_id, strings(exc.key, **exc.params))
            await self._recover(chat_id, strings)
            return
        except Exception as exc:
            log.exception("playback failed in %s", chat_id)
            await self._say(chat_id, strings("err.unknown", error=str(exc)[:160]))
            await self._recover(chat_id, strings)
            return

        self._failed[chat_id] = 0
        queue = self.queue(chat_id)
        queue.paused = False
        queue.mark_started()
        played = await self._store.bump_plays(chat_id, track.title)
        log.info("playing %r in %s (#%s)", track.title, chat_id, played)
        await self._announce(chat_id, track, played, strings)

    async def _recover(self, chat_id: int, strings: Strings) -> None:
        """تراك مش راضي يتشغّل: عدّيه وكمّل اللي بعده.

        من غير ده الطابور كان بيقف على تراك بايظ والكول يفضل ساكت.
        بعد MAX_FAILED مرات ورا بعض بنوقف بدل ما نلفّ على الطابور كله.
        """
        failures = self._failed.get(chat_id, 0) + 1
        self._failed[chat_id] = failures
        queue = self.queue(chat_id)
        queue.mark_stopped()

        if failures >= MAX_FAILED:
            self._failed[chat_id] = 0
            queue.clear()
            await self._say(chat_id, strings("play.gave_up"))
            return

        following = queue.advance(finished=False)  # skip، مش finished
        if following is None:
            return
        await self._play(chat_id, following)

    async def _refresh_if_needed(self, chat_id: int, track: Track, limit: int,
                                 strings: Strings) -> Track | None:
        """الملف ممكن يكون اتمسح من التنزيلات (أو الكاش شاله)، بننزّله تاني.

        يوتيوب كمان: الكاش بيمسح القديم، فتراك مستني دوره ممكن يلاقي ملفه
        اتشال. لو الكوكيز موجودة ينفع ننزّله تاني، لو مش موجودة الرسالة
        بتقول للمستخدم السبب.
        """
        if track.source not in ("soundcloud", "youtube"):
            return track
        if track.target and Path(track.target).exists():
            return track
        if not track.webpage:
            await self._say(chat_id, strings("src.not_playable",
                                             reason=strings("src.file_gone")))
            return None

        try:
            fresh = await limits.run_download(
                sources.resolve_url, track.webpage, limit, self._config.download_dir
            )
        except sources.SourceError as exc:
            await self._say(chat_id, strings("src.not_playable",
                                             reason=strings(exc.key, **exc.params)))
            return None

        fresh.requester_id = track.requester_id
        fresh.requester_name = track.requester_name
        return fresh

    # ---------- الكارت ----------

    async def send_card(self, chat_id: int, track: Track, played: int = 0) -> None:
        """ابعت كارت «بيتشغّل دلوقتي» (صورة لو الصور شغالة، وإلا نص)."""
        strings = await self.strings(chat_id)
        await self._announce(chat_id, track, played, strings)

    async def _announce(self, chat_id: int, track: Track, played: int,
                        strings: Strings) -> None:
        loop_mode = self.queue(chat_id).loop
        details = strings(
            "np.details",
            requester=track.requester_name or strings("common.unknown_user"),
            duration=mmss(track.duration),
            loop=strings(f"ctrl.loop_{loop_mode}"),
        )
        caption = strings("np.card", title=track.title, details=details)
        if played > 1:
            caption += "\n" + strings("np.track_number", number=played)

        elapsed = self.queue(chat_id).elapsed()
        image = await self._thumbs.get(track, strings.code, played, elapsed)
        keyboard = controls_keyboard(strings, self.queue(chat_id).paused)
        try:
            if image is not None:
                await self._bot.send_photo(chat_id, photo=str(image), caption=caption,
                                           reply_markup=keyboard)
            else:
                await self._bot.send_message(chat_id, caption, reply_markup=keyboard)
        except Exception:
            log.exception("could not send the now-playing card")

    # ---------- نهاية التراك والتخطي ----------

    async def on_finished(self, chat_id: int) -> None:
        """بيتنادى من py-tgcalls لما التراك يخلص لوحده."""
        async with self._lock(chat_id):
            queue = self.queue(chat_id)
            track = queue.advance(finished=True)
            if track is None:
                await self._finish(chat_id)
                return
            await self._play(chat_id, track)

    async def skip(self, chat_id: int) -> bool:
        async with self._lock(chat_id):
            queue = self.queue(chat_id)
            if queue.current() is None:
                return False
            track = queue.advance(finished=False)
            if track is None:
                await self._finish(chat_id)
                return True
            await self._play(chat_id, track)
            return True

    async def _finish(self, chat_id: int) -> None:
        """الطابور خلص: اطلع من الكول وبلّغ."""
        await self._voice.leave(chat_id)
        queue = self.queue(chat_id)
        queue.paused = False
        queue.mark_stopped()
        strings = await self.strings(chat_id)
        await self._say(chat_id, strings("queue.ended"))

    # ---------- التحكم ----------

    async def pause(self, chat_id: int) -> bool:
        if not await self._voice.pause(chat_id):
            return False
        queue = self.queue(chat_id)
        queue.paused = True
        queue.mark_paused()
        return True

    async def resume(self, chat_id: int) -> bool:
        if not await self._voice.resume(chat_id):
            return False
        queue = self.queue(chat_id)
        queue.paused = False
        queue.mark_resumed()
        return True

    async def volume(self, chat_id: int, level: int) -> bool:
        return await self._voice.volume(chat_id, max(1, min(200, level)))

    async def mute(self, chat_id: int) -> bool:
        return await self._voice.mute(chat_id)

    async def unmute(self, chat_id: int) -> bool:
        return await self._voice.unmute(chat_id)

    def ping(self) -> int:
        return self._voice.ping

    async def autoleave_tick(self) -> list[int]:
        """لفة واحدة: أي كول فاضي (مفيش حد غير المساعد) نخرج منه.

        الفايدة على سيرفر 1 جيجا: سترين ميت مابياكلش ffmpeg وباندويدث.
        """
        left = []
        for chat_id in self._queues.playing_chats():
            settings = await self._store.get_settings(chat_id)
            if not settings.get("autoleave", True):
                continue
            if await self._voice.participant_count(chat_id) > 1:
                continue
            log.info("autoleave: nobody left in %s", chat_id)
            await self.stop(chat_id)
            strings = await self.strings(chat_id)
            await self._say(chat_id, strings("auto.left"))
            left.append(chat_id)
        return left

    async def autoleave_watch(self, interval: int = 60) -> None:
        while True:
            try:
                await asyncio.sleep(interval)
                await self.autoleave_tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("autoleave tick failed")

    def active(self) -> list[tuple[int, str]]:
        """الشاتات اللي بيتشغّل فيها حاجة دلوقتي."""
        found = []
        for chat_id in self._queues.playing_chats():
            track = self._queues.get(chat_id).current()
            if track is not None:
                found.append((chat_id, track.title))
        return found

    async def stop(self, chat_id: int) -> bool:
        async with self._lock(chat_id):
            queue = self.queue(chat_id)
            queue.clear()
            return await self._voice.leave(chat_id)

    # ---------- التصويت ----------

    async def vote_skip(self, chat_id: int, user_id: int) -> VoteResult:
        settings = await self._store.get_settings(chat_id)
        if not settings["vote_skip"]:
            return VoteResult("disabled")

        queue = self.queue(chat_id)
        if queue.current() is None:
            return VoteResult("nothing")

        if user_id in queue.voters:
            return VoteResult("already", len(queue.voters), 0)

        queue.voters.add(user_id)
        listeners = await self._voice.participant_count(chat_id)
        needed = self._needed(listeners, settings)
        count = len(queue.voters)

        if count >= needed:
            return VoteResult("passed", count, needed)
        return VoteResult("added", count, needed)

    @staticmethod
    def _needed(listeners: int, settings: dict) -> int:
        """كام صوت محتاجين. الفويس فيه المساعد نفسه، فبنطرحه.

        لو تليجرام مارجّعش عدد اللي في الكول (بيحصل في شاتات كتير)،
        مش بنخلي صوت واحد يكفي — بنطلب اتنين على الأقل.
        """
        people = max(1, listeners - 1)
        percent = int(settings["vote_percent"])
        needed = max(1, math.ceil(people * percent / 100))
        if listeners <= 1:
            return max(needed, 2)
        return needed

    # ---------- للعرض ----------

    async def now_playing(self, chat_id: int) -> Track | None:
        return self.queue(chat_id).current()

    def playing_count(self) -> int:
        return self._queues.playing()
