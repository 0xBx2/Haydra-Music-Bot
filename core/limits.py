"""حدود على الشغل التقيل.

كل تراك بيتنزّل ورا عملية yt-dlp، وكل عملية زي دي بتاخد حوالي 40 ميجا
رام، والغلاف بيتنزّل في عملية تانية. على سيرفر 1 جيجا لو عشر ناس ضغطوا
/play في نفس اللحظة، السيرفر بيخلص رام والـ OOM بيقتل البوت.

عشان كده التنزيلات بتعدّي من هنا: عدد محدود في نفس الوقت، والباقي
مستني دوره. الحد من MAX_PARALLEL_DOWNLOADS (الافتراضي 2).
"""

from __future__ import annotations

import asyncio
import logging

log = logging.getLogger(__name__)

DEFAULT_LIMIT = 2

_limit = DEFAULT_LIMIT
_semaphore: asyncio.Semaphore | None = None
_active = 0  # كام واحد شغال دلوقتي
peak = 0  # أعلى عدد شغال في نفس اللحظة، بيتصفّر مع configure — للاختبار واللوج


def configure(limit: int) -> int:
    """حدّد عدد التنزيلات المتزامنة. بيتنده من bot.py عند التشغيل."""
    global _limit, _semaphore, peak, _active
    _limit = max(1, int(limit))
    _semaphore = None
    peak = 0
    _active = 0
    return _limit


def limit() -> int:
    return _limit


def _slots() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(_limit)
    return _semaphore


class _Slot:
    """مكان واحد: بياخده، ويسيبه في الآخر مهما حصل."""

    async def __aenter__(self) -> None:
        global _active, peak
        await _slots().acquire()
        _active += 1
        peak = max(peak, _active)
        return None

    async def __aexit__(self, *exc) -> None:
        global _active
        _active -= 1
        _slots().release()
        return None


def download_slot() -> _Slot:
    """استخدمه: async with limits.download_slot(): ..."""
    return _Slot()


async def run_download(func, *args, **kwargs):
    """نفس to_thread، بس بعدّاد. للنداءات اللي بتوقف (yt-dlp، ffprobe)."""
    async with download_slot():
        return await asyncio.to_thread(func, *args, **kwargs)
