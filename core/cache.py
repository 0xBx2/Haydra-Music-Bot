"""كاش التنزيلات: نفس التراك مايتنزّلش مرتين، والقديم بيتشال لوحده.

المشكلة اللي بيحلها: مجلد downloads بيكبر على طول. كل تراك بيتنزّل مرة
وبيفضل، والقرص على السيرفر صغير (1 جيجا)، فبعد فترة البوت بيقع مش لأن
فيه زحمة، لأن مفيش مكان.

القواعد:
  * المفتاح هو id التراك من الموقع، والملف اسمه هو المفتاح.
  * طلب نفس التراك تاني بيرجّع الملف اللي موجود، من غير تنزيل.
  * آخر استخدام بيتسجل في وقت تعديل الملف، فالمدة بتتحسب من آخر مرة
    اتشغّل فيها، مش من أول مرة اتنزّل.
  * التنظيف: الأول اللي عدّت مدته، وبعدين الأقدم استخدامًا لحد ما الحجم
    يرجع تحت السقف.

المفتاح بييجي من بيانات الموقع، يعني من نت مش من عندنا، فبنتأكد إنه
حروف وأرقام بس قبل ما نستخدمه في اسم ملف.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

SAFE_KEY = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
PARTIAL_SUFFIXES = (".part", ".ytdl", ".temp")


@dataclass
class CacheStats:
    """نتيجة التنظيف، عشان اللوج يقول حصل إيه."""

    removed: int = 0
    freed: int = 0
    size: int = 0
    kept: int = 0


def safe_key(key: str) -> str | None:
    """المفتاح ده يصلح يبقى اسم ملف؟"""
    text = (key or "").strip()
    return text if SAFE_KEY.match(text) else None


class DownloadCache:
    def __init__(self, directory: Path, max_bytes: int, ttl_seconds: int) -> None:
        self.directory = Path(directory)
        self.max_bytes = max(0, int(max_bytes))
        self.ttl_seconds = max(0, int(ttl_seconds))

    # ---------- الاستخدام ----------

    def lookup(self, key: str) -> Path | None:
        """الملف موجود وطازه؟ بيرجّع مساره، أو None لو محتاج تنزيل."""
        name = safe_key(key)
        if name is None:
            return None
        try:
            matches = [
                path for path in self.directory.glob(f"{name}.*")
                if path.is_file()
                and path.suffix not in PARTIAL_SUFFIXES
                and path.stat().st_size > 0
            ]
        except OSError:
            return None
        if not matches:
            return None
        newest = max(matches, key=lambda path: path.stat().st_mtime)
        if self.ttl_seconds and self._expired(newest):
            return None
        return newest

    def touch(self, path: Path) -> None:
        """سجّل إن التراك ده اتستخدم دلوقتي."""
        try:
            Path(path).touch()
        except OSError:
            pass

    def store(self, path: Path) -> Path:
        """بعد تنزيل ناجح: سجّل الاستخدام ونظّف لو الحجم زاد."""
        self.touch(path)
        self.prune()
        return Path(path)

    # ---------- التنظيف ----------

    def entries(self) -> list[tuple[Path, int, float]]:
        """كل ملفات الكاش: (المسار، الحجم، وقت آخر استخدام)."""
        found = []
        try:
            for path in self.directory.iterdir():
                if not path.is_file() or path.suffix in PARTIAL_SUFFIXES:
                    continue
                stat = path.stat()
                found.append((path, stat.st_size, stat.st_mtime))
        except OSError:
            return []
        return found

    def size(self) -> int:
        return sum(size for _, size, _ in self.entries())

    def _expired(self, path: Path) -> bool:
        try:
            return (time.time() - path.stat().st_mtime) > self.ttl_seconds
        except OSError:
            return True

    def prune(self) -> CacheStats:
        """اشطب المنتهي، وبعدين الأقدم لحد ما الحجم يرجع تحت السقف."""
        files = self.entries()
        stats = CacheStats()
        alive = []

        for path, size, mtime in files:
            if self.ttl_seconds and (time.time() - mtime) > self.ttl_seconds:
                if self._remove(path):
                    stats.removed += 1
                    stats.freed += size
                continue
            alive.append((path, size, mtime))

        total = sum(size for _, size, _ in alive)
        if self.max_bytes and total > self.max_bytes:
            for path, size, _ in sorted(alive, key=lambda item: item[2]):
                if total <= self.max_bytes:
                    break
                if self._remove(path):
                    stats.removed += 1
                    stats.freed += size
                    total -= size
                    alive = [item for item in alive if item[0] != path]

        stats.kept = len(alive)
        stats.size = total
        if stats.removed:
            log.info("🧹 cache: شلت %s ملف (%.1f ميجا)، فاضل %.1f ميجا",
                     stats.removed, stats.freed / 1048576, stats.size / 1048576)
        return stats

    @staticmethod
    def _remove(path: Path) -> bool:
        try:
            path.unlink()
            return True
        except OSError:
            return False
