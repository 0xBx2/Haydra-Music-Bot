"""صورة «بيتشغّل دلوقتي».

بنرسمها بـ Pillow مرة واحدة لكل تراك، وبنخزّنها في cache/thumbs عشان
مانرسمهاش تاني لما نفس التراك يتشغّل. الرسم بلوكينج (CPU)، فبيمشي في
thread منفصل.

حاجتين مهمين عن العربي هنا:

  * لو Pillow متبني بـ Raqm (وده اللي بيحصل مع الـ wheels العادية)،
    بيعمل توصيل الحروف وترتيب الاتجاه لوحده. بنبعتله النص زي ما هو
    وبنقول direction="rtl" وخلاص. لو عملنا reshaper+bidi كمان، النص
    بيتعالج مرتين ويطلع مقلوب.
  * من غير Raqm، بنعملها بإيدينا: arabic_reshaper + python-bidi.

والخط: لازم خط فيه عربي ولاتيني مع بعض. DejaVuSans فيه الاتنين؛
Noto Sans Arabic فيه عربي بس (الحروف اللاتينية بتطلع مربعات). لو مفيش
خط صالح، الصور بتتقفل والبوت بيكمل بالرسالة النصية.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path

from sources import Track, mmss

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 640, 360
MARGIN = 36
MAX_CACHE_FILES = 300

# لازم الخط يكون فيه الحرفين دول، وإلا الصورة هتطلع مربعات.
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
)

ARABIC_RANGES = (
    (0x0600, 0x06FF),
    (0x0750, 0x077F),
    (0x08A0, 0x08FF),
    (0xFB50, 0xFDFF),
    (0xFE70, 0xFEFF),
)

BG_TOP = (18, 20, 28)
BG_BOTTOM = (32, 36, 52)
ACCENT = (88, 196, 255)
TEXT = (238, 240, 248)
DIM = (150, 158, 178)

LABEL_NOW = "بيتشغّل دلوقتي"
LABEL_BY = "طلبه: {name}"
LABEL_SOURCE = {"soundcloud": "ساوند كلاود", "radio": "راديو", "file": "ملف",
                "telegram": "تليجرام", "url": "لينك"}


def has_arabic(text: str) -> bool:
    return any(any(start <= ord(ch) <= end for start, end in ARABIC_RANGES) for ch in text)


def _font_has(path: str, char: str) -> bool:
    """الخط فيه الشكل ده فعلاً؟ (الحرف الغائب بيرجع مربع فاضي)."""
    try:
        from PIL import ImageFont

        font = ImageFont.truetype(path, 24)
        missing = font.getmask("\ue000")
        probe = font.getmask(char)
        return (probe.size, bytes(probe)) != (missing.size, bytes(missing))
    except Exception:
        return False


class Thumbnails:
    def __init__(self, cache_dir: Path, preferred_font: str = "") -> None:
        self._dir = cache_dir / "thumbs"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._path = self._pick_font(preferred_font)
        self.enabled = bool(self._path) and self._pillow_ok()
        if not self.enabled:
            log.warning(
                "⚠️ الصور مقفولة: مفيش خط فيه عربي ولاتيني (سطّب fonts-dejavu-core) "
                "أو Pillow مش موجود. البوت شغال بالرسايل بس."
            )

    @staticmethod
    def _pillow_ok() -> bool:
        try:
            import PIL  # noqa: F401

            return True
        except Exception:
            return False

    @staticmethod
    def _pick_font(preferred: str) -> str | None:
        for path in ((preferred,) if preferred else ()) + FONT_CANDIDATES:
            if Path(path).is_file() and _font_has(path, "A") and _font_has(path, "ب"):
                return path
        return None

    # ---------- نص ----------

    @staticmethod
    def _raqm() -> bool:
        try:
            from PIL import features

            return bool(features.check("raqm"))
        except Exception:
            return False

    def _shape(self, text: str) -> tuple[str, str | None]:
        """(النص اللي هيتكتب، اتجاهه).

        مع Raqm: النص زي ما هو واتجاه rtl للعربي.
        من غير Raqm: توصيل وترتيب بإيدينا وبعدها نكتب ltr.
        """
        rtl = "rtl" if has_arabic(text) else None
        if self._raqm():
            return text, rtl
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display

            return get_display(arabic_reshaper.reshape(text)), None
        except Exception:
            return text, None

    # ---------- الكاش ----------

    def _cache_path(self, track: Track) -> Path:
        key = f"{track.title}|{track.requester_name}|{track.source}"
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
        return self._dir / f"{digest}.jpg"

    def _prune(self) -> None:
        files = sorted(self._dir.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
        for old in files[:-MAX_CACHE_FILES]:
            try:
                old.unlink()
            except OSError:
                pass

    # ---------- الرسم ----------

    def _measure(self, draw, text: str, font) -> float:
        shaped, direction = self._shape(text)
        return draw.textlength(shaped, font=font, direction=direction)

    def _wrap(self, draw, text: str, font, max_width: float, max_lines: int) -> list[str]:
        words = text.split()
        lines: list[str] = []
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if self._measure(draw, candidate, font) <= max_width or not line:
                line = candidate
            else:
                lines.append(line)
                line = word
            if len(lines) == max_lines:
                break
        if line and len(lines) < max_lines:
            lines.append(line)
        return lines

    def _write(self, draw, x: float, y: float, text: str, font, fill, anchor: str) -> None:
        shaped, direction = self._shape(text)
        draw.text((x, y), shaped, font=font, fill=fill, anchor=anchor, direction=direction)

    def _render(self, track: Track) -> Path:
        from PIL import Image, ImageDraw, ImageFont

        image = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
        draw = ImageDraw.Draw(image)

        for y in range(HEIGHT):
            ratio = y / HEIGHT
            colour = tuple(
                int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * ratio) for i in range(3)
            )
            draw.line([(0, y), (WIDTH, y)], fill=colour)

        draw.rectangle([0, 0, 8, HEIGHT], fill=ACCENT)

        title_font = ImageFont.truetype(self._path, 40)
        artist_font = ImageFont.truetype(self._path, 24)
        small_font = ImageFont.truetype(self._path, 19)

        text_width = WIDTH - (MARGIN * 2)
        right = WIDTH - MARGIN

        self._write(draw, right, MARGIN, LABEL_NOW, small_font, ACCENT, "ra")

        artist, title = track.artist_title
        y = 118
        for line in self._wrap(draw, title, title_font, text_width, 2):
            self._write(draw, right, y, line, title_font, TEXT, "ra")
            y += 50

        if artist:
            self._write(draw, right, y + 6, artist, artist_font, DIM, "ra")

        self._write(draw, right, HEIGHT - MARGIN - 24,
                    LABEL_BY.format(name=track.requester_name or "حد"),
                    small_font, DIM, "ra")

        bits = [LABEL_SOURCE.get(track.source, track.source)]
        if track.duration:
            bits.append(mmss(track.duration))
        self._write(draw, MARGIN, HEIGHT - MARGIN - 24, " · ".join(bits), small_font, DIM, "la")

        path = self._cache_path(track)
        image.save(path, "JPEG", quality=86)
        self._prune()
        return path

    async def get(self, track: Track) -> Path | None:
        if not self.enabled:
            return None

        cached = self._cache_path(track)
        if cached.exists():
            return cached

        try:
            return await asyncio.to_thread(self._render, track)
        except Exception:
            log.exception("thumbnail failed")
            return None
