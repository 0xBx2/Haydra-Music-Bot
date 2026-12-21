"""الطابور: منطق بس.

الملف ده مش عارف حاجة عن تليجرام ولا عن الصوت. بياخد تراكات وبيقول التراك
الجاي إيه. عشان كده سهل تختبره لوحده، وأي باج في التخطي بيبان هنا الأول.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

from core.sources import Track

LOOP_MODES = ("off", "one", "all")


def _keys(track: Track) -> set[str]:
    """كل الطرق اللي ممكن نتعرف بيها على نفس التراك."""
    return {value for value in (track.webpage, track.target) if value}


@dataclass
class ChatQueue:
    """طابور جروب واحد."""

    tracks: list[Track] = field(default_factory=list)
    index: int = -1  # مكان اللي بيتشغّل دلوقتي، -1 يعني لسه مبدأناش
    loop: str = "off"  # off | one | all
    paused: bool = False
    voters: set[int] = field(default_factory=set)
    # توقيت التشغيل، عشان شريط التقدّم في الكارت
    started_at: float = 0.0  # time.monotonic لما التراك بدأ
    paused_at: float = 0.0  # وقت الإيقاف المؤقت، 0 لو مش موقوف

    # ---------- إضافة ----------

    def add(self, track: Track) -> int:
        """ضيف تراك في الآخر، وارجّع مكانه (يبدأ من 1)."""
        self.tracks.append(track)
        return len(self.tracks)

    def position_of(self, track: Track) -> int | None:
        """نفس التراك موجود في الطابور خلاص؟ بيرجّع مكانه (من 1).

        المقارنة باللينك الأصلي (webpage) لأنه هو اللي بيفضل ثابت، وبعدين
        بالملف. نفس التراك مرتين في نفس الجروب بيزعّل الناس ومابيفيدش.
        """
        keys = _keys(track)
        for place, existing in enumerate(self.tracks, start=1):
            if keys & _keys(existing):
                return place
        return None

    # ---------- الحالة ----------

    def current(self) -> Track | None:
        if 0 <= self.index < len(self.tracks):
            return self.tracks[self.index]
        return None

    def is_empty(self) -> bool:
        return not self.tracks

    def upcoming(self, limit: int = 10) -> list[Track]:
        start = self.index + 1 if self.index >= 0 else 0
        return self.tracks[start:start + limit]

    def total(self) -> int:
        return len(self.tracks)

    # ---------- التوقيت ----------

    def mark_started(self) -> None:
        self.started_at = time.monotonic()
        self.paused_at = 0.0

    def mark_paused(self) -> None:
        if self.started_at and not self.paused_at:
            self.paused_at = time.monotonic()

    def mark_resumed(self) -> None:
        if self.started_at and self.paused_at:
            self.started_at += time.monotonic() - self.paused_at
            self.paused_at = 0.0

    def mark_stopped(self) -> None:
        self.started_at = 0.0
        self.paused_at = 0.0

    def elapsed(self) -> int:
        """الثواني اللي فاتت من التراك الحالي."""
        if not self.started_at:
            return 0
        end = self.paused_at or time.monotonic()
        return max(0, int(end - self.started_at))

    # ---------- الحركة ----------

    def advance(self, finished: bool) -> Track | None:
        """التراك الجاي. finished=True يعني اللي كان شغال خلص لوحده.

        * loop one + خلص لوحده  -> نفس التراك تاني
        * loop one + تخطي       -> اللي بعده (التخطي معناه مش عايزه)
        * loop all + آخر واحد   -> نرجع للأول
        * غير كده + آخر واحد    -> None (الطابور خلص)
        """
        if not self.tracks:
            return None

        if finished and self.loop == "one" and self.current() is not None:
            self.voters.clear()
            return self.current()

        next_index = self.index + 1
        if next_index >= len(self.tracks):
            if self.loop == "all":
                next_index = 0
            else:
                self.index = len(self.tracks)  # بعد الآخر
                self.voters.clear()
                return None

        self.index = next_index
        self.voters.clear()
        return self.tracks[next_index]

    def clear(self) -> int:
        """فضّي الطابور، وارجّع عدد اللي اتشال."""
        removed = len(self.tracks)
        self.tracks.clear()
        self.index = -1
        self.voters.clear()
        self.paused = False
        self.mark_stopped()
        return removed

    def shuffle(self) -> None:
        """اخلط اللي جاي بس، من غير ما نلمس اللي بيتشغّل دلوقتي."""
        if self.index < 0:
            random.shuffle(self.tracks)
            return
        head = self.tracks[: self.index + 1]
        tail = self.tracks[self.index + 1:]
        random.shuffle(tail)
        self.tracks = head + tail

    def reset_playhead(self) -> None:
        """للبلاي ليست: نبدأ من أول تراك تاني."""
        self.index = -1
        self.voters.clear()


class Queues:
    """طابور لكل جروب."""

    def __init__(self) -> None:
        self._queues: dict[int, ChatQueue] = {}

    def get(self, chat_id: int) -> ChatQueue:
        return self._queues.setdefault(chat_id, ChatQueue())

    def drop(self, chat_id: int) -> None:
        self._queues.pop(chat_id, None)

    def playing(self) -> int:
        return sum(1 for q in self._queues.values() if q.current() is not None)

    def playing_chats(self) -> list[int]:
        return [chat_id for chat_id, q in self._queues.items() if q.current() is not None]

    def known_chats(self) -> int:
        return len(self._queues)
