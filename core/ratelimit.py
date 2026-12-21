"""حد على الزنّ: ماحدش يقدر يولّع تنزيلات ورا بعضه.

كل /play معناه تنزيل على السيرفر. لو حد ضغط /play عشرين مرة في دقيقة،
الطابور بيكبر والتنزيلات بتتصفّ، والناس التانية مستنية. الحد هنا بسيط:
نافذة متحركة (sliding window) لكل مستخدم ولكل جروب.

الرد بيقول للمستخدم يستنى كام ثانية، مش «مش مسموح» من غير سبب.
"""

from __future__ import annotations

import time
from collections import deque

USER_LIMIT = 5  # كام طلب من نفس المستخدم
USER_WINDOW = 60  # في كام ثانية
CHAT_LIMIT = 15  # كام طلب في نفس الجروب
CHAT_WINDOW = 60
MAX_KEYS = 5000  # أقصى عدد مفاتيح محفوظة، عشان الذاكرة ماتكبرش

now = time.monotonic  # منفصلة عشان الاختبارات تحط ساعة مزيّفة


class SlidingWindow:
    """كام طلب حصل في آخر نافذة زمنية."""

    def __init__(self, limit: int, window: float) -> None:
        self.limit = max(1, int(limit))
        self.window = float(window)
        self._hits: dict[object, deque[float]] = {}

    def _recent(self, key, moment: float) -> deque[float]:
        hits = self._hits.get(key)
        if hits is None:
            hits = deque()
            self._hits[key] = hits
        while hits and moment - hits[0] >= self.window:
            hits.popleft()
        return hits

    def hit(self, key) -> int:
        """سجّل طلب. بيرجّع 0 لو مسموح، أو الثواني اللي يستنىها."""
        moment = now()
        if len(self._hits) > MAX_KEYS:
            self._forget_old(moment)

        hits = self._recent(key, moment)
        if len(hits) >= self.limit:
            return max(1, int(self.window - (moment - hits[0]) + 0.999))
        hits.append(moment)
        return 0

    def count(self, key) -> int:
        return len(self._recent(key, now()))

    def reset(self, key=None) -> None:
        if key is None:
            self._hits.clear()
        else:
            self._hits.pop(key, None)

    def _forget_old(self, moment: float) -> None:
        stale = [key for key, hits in self._hits.items()
                 if not hits or moment - hits[-1] >= self.window]
        for key in stale:
            self._hits.pop(key, None)


users = SlidingWindow(USER_LIMIT, USER_WINDOW)
chats = SlidingWindow(CHAT_LIMIT, CHAT_WINDOW)


def check(user_id: int, chat_id: int) -> int:
    """سجّل طلب تقيل من المستخدم ده. بيرجّع 0 أو الثواني اللي يستنىها."""
    wait = users.hit(user_id)
    if wait:
        return wait
    return chats.hit(chat_id)


def reset() -> None:
    users.reset()
    chats.reset()
