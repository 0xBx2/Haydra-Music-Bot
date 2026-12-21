"""كارت «بيتشغّل دلوقتي».

بنرسمه بـ Pillow مرة واحدة لكل تراك وبنخزّنه في cache/thumbs، عشان ما
نرسمهوش تاني لما نفس التراك يتشغّل. الرسم بلوكينج (CPU)، فبيمشي في
thread منفصل.

أربع حاجات مهمين هنا:

  * العربي: لو Pillow متبني بـ Raqm بيعمل توصيل الحروف وترتيب الاتجاه
    لوحده، فبنبعتله النص زي ما هو مع direction="rtl". لو عملنا
    reshaper+bidi كمان، النص بيتعالج مرتين ويطلع مقلوب.
  * الخط: لازم خط فيه عربي ولاتيني مع بعض (DejaVuSans). Noto Sans Arabic
    فيه عربي بس، والحروف اللاتينية بتطلع مربعات معاه.
  * الصورة الشخصية: دايرة من assets/avatar.jpg، مقصوصة من النص ومتخزنة
    في الذاكرة. لو الملف مش موجود بنرسم بديل بسيط بدل ما نقع.
  * فيه أكتر من ستايل (STYLES تحت)، كل واحد تركيب مختلف. تقدر تختار
    واحد بـ CARD_STYLE في .env، أو تشوفهم كلهم بـ preview().
"""

from __future__ import annotations

import asyncio
import colorsys
import hashlib
import logging
from pathlib import Path

from helpers import i18n
from core.sources import Track, mmss

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 640, 360
MARGIN = 34
MAX_CACHE_FILES = 300
AVATAR_SUPERSAMPLE = 4  # نرسم الدايرة كبيرة وبعدين نصغّرها، عشان الحواف تبقى ناعمة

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

STYLES = ("classic", "split", "centered", "wave", "bold")

BG = (16, 18, 26)
TEXT = (240, 242, 250)
DIM = (154, 162, 182)


# ----------------------------------------------------------------------
# أدوات
# ----------------------------------------------------------------------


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


def _accent(seed: str) -> tuple[int, int, int]:
    """لون مشتق من اسم التراك، فكل أغنية ليها جو مختلف وثابت."""
    digest = hashlib.sha1(seed.encode("utf-8")).digest()
    hue = digest[0] / 255
    r, g, b = colorsys.hsv_to_rgb(hue, 0.55, 0.95)
    return int(r * 255), int(g * 255), int(b * 255)


def _mix(a, b, ratio: float):
    return tuple(int(a[i] + (b[i] - a[i]) * ratio) for i in range(3))


class Thumbnails:
    def __init__(self, cache_dir: Path, preferred_font: str = "",
                 avatar_path: Path | None = None, style: str = "classic") -> None:
        self._dir = cache_dir / "thumbs"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._font_path = self._pick_font(preferred_font)
        self._avatar_path = avatar_path or (cache_dir.parent / "assets" / "avatar.jpg")
        self._avatar_cache: dict[int, object] = {}
        self.style = style if style in STYLES else "classic"
        self.enabled = bool(self._font_path) and self._pillow_ok()
        if not self.enabled:
            log.warning(i18n.default()("err.thumbs_disabled"))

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

    # ---------- الكاش ----------

    def _cache_path(self, track: Track, lang: str, style: str, number: int) -> Path:
        key = f"{track.title}|{track.requester_name}|{track.source}|{lang}|{style}|{number}"
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
        return self._dir / f"{digest}.jpg"

    def _prune(self) -> None:
        files = sorted(self._dir.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
        for old in files[:-MAX_CACHE_FILES]:
            try:
                old.unlink()
            except OSError:
                pass

    # ---------- الصورة الشخصية ----------

    def _avatar(self, size: int):
        """دايرة الصورة الشخصية بالحجم المطلوب، متخزنة في الذاكرة."""
        from PIL import Image, ImageDraw, ImageFilter

        if size in self._avatar_cache:
            return self._avatar_cache[size]

        big = size * AVATAR_SUPERSAMPLE
        source = None
        if self._avatar_path and Path(self._avatar_path).is_file():
            try:
                source = Image.open(self._avatar_path).convert("RGB")
            except Exception:
                log.warning("avatar %s could not be opened", self._avatar_path)

        if source is None:
            source = self._placeholder_avatar(big)

        # قص مربع من النص، بعدين تصغير
        width, height = source.size
        side = min(width, height)
        source = source.crop(((width - side) // 2, (height - side) // 2,
                              (width + side) // 2, (height + side) // 2))
        source = source.resize((big, big), Image.LANCZOS)

        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(big // 120))  # حواف أنعم

        circle = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        circle.paste(source, (0, 0), mask)
        circle = circle.resize((size, size), Image.LANCZOS)

        self._avatar_cache[size] = circle
        return circle

    @staticmethod
    def _placeholder_avatar(size: int):
        """بديل لما مفيش صورة: دايرة متدرجة وعليها نوتة مرسومة."""
        from PIL import Image, ImageDraw

        image = Image.new("RGB", (size, size), (30, 34, 48))
        draw = ImageDraw.Draw(image)
        for y in range(size):
            ratio = y / size
            draw.line([(0, y), (size, y)], fill=_mix((60, 90, 140), (120, 80, 180), ratio))

        unit = size / 100
        head = (34 * unit, 64 * unit, 56 * unit, 80 * unit)
        draw.ellipse(head, fill=(250, 250, 255))
        draw.rounded_rectangle(
            (53 * unit, 26 * unit, 58 * unit, 72 * unit),
            radius=int(2 * unit), fill=(250, 250, 255),
        )
        draw.polygon(
            [(58 * unit, 26 * unit), (78 * unit, 34 * unit), (78 * unit, 44 * unit),
             (58 * unit, 36 * unit)],
            fill=(250, 250, 255),
        )
        return image

    def _draw_avatar(self, image, center: tuple[int, int], size: int,
                     accent: tuple[int, int, int], ring: int = 5) -> None:
        """حط الدايرة في مكانها، وحواليها حلقة بلون التراك."""
        from PIL import ImageDraw

        circle = self._avatar(size)
        x = int(center[0] - size / 2)
        y = int(center[1] - size / 2)

        if ring:
            draw = ImageDraw.Draw(image)
            pad = ring
            draw.ellipse((x - pad, y - pad, x + size + pad, y + size + pad),
                         outline=accent + (255,), width=ring)

        image.paste(circle, (x, y), circle)

    # ---------- الخلفية ----------

    def _backdrop(self, seed: str, style: str):
        """خلفية متدرجة + بقعة ضوء ناعمة بلون التراك."""
        from PIL import Image, ImageDraw, ImageFilter

        accent = _accent(seed)
        image = Image.new("RGB", (WIDTH, HEIGHT), BG)
        draw = ImageDraw.Draw(image)

        for y in range(HEIGHT):
            ratio = y / HEIGHT
            draw.line([(0, y), (WIDTH, y)], fill=_mix(BG, _mix(BG, accent, 0.18), ratio))

        glow = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        glow_draw = ImageDraw.Draw(glow)
        cx = WIDTH * (0.18 if style in ("classic", "wave") else 0.5)
        cy = HEIGHT * (0.35 if style == "centered" else 0.5)
        radius = int(WIDTH * 0.42)
        glow_draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                          fill=_mix(accent, (0, 0, 0), 0.35))
        glow = glow.filter(ImageFilter.GaussianBlur(90))
        image = Image.blend(image, Image.blend(image, glow, 0.55), 0.5)

        # فينييت: الأطراف أغمق شوية، بيدي عمق للكارت
        vignette = Image.new("L", (WIDTH, HEIGHT), 0)
        vdraw = ImageDraw.Draw(vignette)
        vdraw.ellipse((-WIDTH * 0.15, -HEIGHT * 0.35, WIDTH * 1.15, HEIGHT * 1.35), fill=255)
        vignette = vignette.filter(ImageFilter.GaussianBlur(120))
        dark = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        image = Image.composite(image, dark, vignette)

        return image, accent

    # ---------- نص ----------

    @staticmethod
    def _raqm() -> bool:
        try:
            from PIL import features

            return bool(features.check("raqm"))
        except Exception:
            return False

    def _shape(self, text: str) -> tuple[str, str | None]:
        rtl = "rtl" if has_arabic(text) else None
        if self._raqm():
            return text, rtl
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display

            return get_display(arabic_reshaper.reshape(text)), None
        except Exception:
            return text, None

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

    # ---------- الستايلات ----------

    def _style_classic(self, track, strings, number):
        """دايرة كبيرة على الشمال طالعة برة الحد، والنص على اليمين."""
        from PIL import ImageDraw, ImageFont

        image, accent = self._backdrop(track.title, "classic")
        draw = ImageDraw.Draw(image)

        self._draw_avatar(image, (72, HEIGHT // 2), 172, accent, ring=6)
        draw = ImageDraw.Draw(image)

        title_font = ImageFont.truetype(self._font_path, 38)
        artist_font = ImageFont.truetype(self._font_path, 22)
        small = ImageFont.truetype(self._font_path, 18)

        right = WIDTH - MARGIN
        self._write(draw, right, 44, strings("card.now"), small, accent, "ra")

        artist, title = track.artist_title
        y = 84
        for line in self._wrap(draw, title, title_font, WIDTH - 280, 2):
            self._write(draw, right, y, line, title_font, TEXT, "ra")
            y += 46

        if artist:
            self._write(draw, right, y + 6, artist, artist_font, DIM, "ra")
            y += 34

        self._pill(draw, (right, HEIGHT - MARGIN - 30), mmss(track.duration), small, accent)
        requester = strings("card.requested_by", name=track.requester_name
                            or strings("common.unknown_user"))
        self._write(draw, right - self._pill_width(draw, mmss(track.duration), small) - 14,
                    HEIGHT - MARGIN - 22, requester, small, DIM, "ra")
        if number:
            self._write(draw, MARGIN, HEIGHT - MARGIN - 22, f"#{number}", small, accent, "la")
        return image

    def _style_split(self, track, strings, number):
        """لوحة لون على اليمين فيها الدايرة، والنص على الشمال."""
        from PIL import ImageDraw, ImageFont

        image, accent = self._backdrop(track.title, "split")
        draw = ImageDraw.Draw(image)

        panel = int(WIDTH * 0.34)
        draw.rectangle([WIDTH - panel, 0, WIDTH, HEIGHT], fill=_mix(BG, accent, 0.35))
        self._draw_avatar(image, (WIDTH - panel // 2, HEIGHT // 2), 150, accent, ring=6)
        draw = ImageDraw.Draw(image)

        title_font = ImageFont.truetype(self._font_path, 34)
        artist_font = ImageFont.truetype(self._font_path, 21)
        small = ImageFont.truetype(self._font_path, 17)

        left = MARGIN
        self._write(draw, left, 46, strings("card.now"), small, accent, "la")

        artist, title = track.artist_title
        y = 88
        for line in self._wrap(draw, title, title_font, WIDTH - panel - 60, 3):
            self._write(draw, left, y, line, title_font, TEXT, "la")
            y += 42

        if artist:
            self._write(draw, left, y + 4, artist, artist_font, DIM, "la")

        self._pill(draw, (left, HEIGHT - MARGIN - 30), mmss(track.duration), small, accent,
                   align="left")
        requester = strings("card.requested_by", name=track.requester_name
                            or strings("common.unknown_user"))
        self._write(draw, left, HEIGHT - MARGIN - 52, requester, small, DIM, "la")
        if number:
            self._write(draw, WIDTH - panel - 20, 46, f"#{number}", small, accent, "ra")
        return image

    def _style_centered(self, track, strings, number):
        """الدايرة في النص فوق، وكل حاجة متوسطة تحتها."""
        from PIL import ImageDraw, ImageFont

        image, accent = self._backdrop(track.title, "centered")
        draw = ImageDraw.Draw(image)

        self._draw_avatar(image, (WIDTH // 2, 96), 132, accent, ring=6)
        draw = ImageDraw.Draw(image)

        title_font = ImageFont.truetype(self._font_path, 34)
        artist_font = ImageFont.truetype(self._font_path, 21)
        small = ImageFont.truetype(self._font_path, 17)

        artist, title = track.artist_title
        y = 186
        for line in self._wrap(draw, title, title_font, WIDTH - 2 * MARGIN, 2):
            self._write(draw, WIDTH // 2, y, line, title_font, TEXT, "ma")
            y += 42

        if artist:
            self._write(draw, WIDTH // 2, y + 2, artist, artist_font, DIM, "ma")

        requester = strings("card.requested_by", name=track.requester_name
                            or strings("common.unknown_user"))
        self._write(draw, WIDTH // 2, HEIGHT - MARGIN - 46, requester, small, DIM, "ma")

        label = f"{mmss(track.duration)}" + (f"  ·  #{number}" if number else "")
        self._pill(draw, (WIDTH // 2, HEIGHT - MARGIN - 8), label, small, accent, align="center")
        return image

    def _style_wave(self, track, strings, number):
        """دايرة طالعة من الحد الشمال تحت، وعنوان كبير فوق يمين."""
        from PIL import ImageDraw, ImageFont

        image, accent = self._backdrop(track.title, "wave")
        draw = ImageDraw.Draw(image)

        # شريط لون رفيع تحت
        draw.rectangle([0, HEIGHT - 6, WIDTH, HEIGHT], fill=accent)

        self._draw_avatar(image, (92, HEIGHT - 74), 180, accent, ring=7)
        draw = ImageDraw.Draw(image)

        title_font = ImageFont.truetype(self._font_path, 40)
        artist_font = ImageFont.truetype(self._font_path, 22)
        small = ImageFont.truetype(self._font_path, 18)

        right = WIDTH - MARGIN
        self._write(draw, right, 40, strings("card.now"), small, accent, "ra")

        artist, title = track.artist_title
        y = 78
        for line in self._wrap(draw, title, title_font, WIDTH - 300, 2):
            self._write(draw, right, y, line, title_font, TEXT, "ra")
            y += 48

        if artist:
            self._write(draw, right, y + 6, artist, artist_font, DIM, "ra")

        self._pill(draw, (right, HEIGHT - 96), mmss(track.duration), small, accent)
        requester = strings("card.requested_by", name=track.requester_name
                            or strings("common.unknown_user"))
        self._write(draw, right - self._pill_width(draw, mmss(track.duration), small) - 16,
                    HEIGHT - 88, requester, small, DIM, "ra")
        if number:
            self._write(draw, right, HEIGHT - 60, f"#{number}", small, accent, "ra")
        return image

    def _style_bold(self, track, strings, number):
        """عنوان ضخم بيملا الكارت، ودايرة صغيرة فوق على اليمين."""
        from PIL import ImageDraw, ImageFont

        image, accent = self._backdrop(track.title, "bold")
        draw = ImageDraw.Draw(image)

        draw.rectangle([0, 0, 10, HEIGHT], fill=accent)
        self._draw_avatar(image, (WIDTH - 86, 78), 100, accent, ring=5)
        draw = ImageDraw.Draw(image)

        title_font = ImageFont.truetype(self._font_path, 48)
        artist_font = ImageFont.truetype(self._font_path, 24)
        small = ImageFont.truetype(self._font_path, 18)

        right = WIDTH - MARGIN
        self._write(draw, MARGIN, 44, strings("card.now"), small, accent, "la")

        artist, title = track.artist_title
        y = 150
        for line in self._wrap(draw, title, title_font, WIDTH - 2 * MARGIN, 2):
            self._write(draw, right, y, line, title_font, TEXT, "ra")
            y += 56

        if artist:
            self._write(draw, right, y + 6, artist, artist_font, DIM, "ra")

        self._pill(draw, (MARGIN, HEIGHT - MARGIN - 30), mmss(track.duration), small, accent,
                   align="left")
        requester = strings("card.requested_by", name=track.requester_name
                            or strings("common.unknown_user"))
        self._write(draw, right, HEIGHT - MARGIN - 22, requester, small, DIM, "ra")
        if number:
            self._write(draw, MARGIN, HEIGHT - MARGIN - 62, f"#{number}", small, accent, "la")
        return image

    # ---------- عنصر المدة ----------

    def _pill_width(self, draw, text: str, font) -> int:
        return int(self._measure(draw, text, font)) + 26

    def _pill(self, draw, position: tuple[int, int], text: str, font, accent,
              align: str = "right") -> None:
        """شريط صغير فيه المدة، زي تاج كده."""
        width = self._pill_width(draw, text, font)
        height = 30
        x, y = position
        if align == "right":
            x -= width
        elif align == "center":
            x -= width // 2
        draw.rounded_rectangle((x, y, x + width, y + height), radius=15,
                               fill=_mix(BG, accent, 0.45), outline=accent, width=1)
        self._write(draw, x + width / 2, y + height / 2, text, font, TEXT, "mm")

    # ---------- الرسم ----------

    def _render(self, track: Track, lang: str, style: str, number: int) -> Path:
        strings = i18n.for_lang(lang)
        builder = getattr(self, f"_style_{style}", self._style_classic)
        image = builder(track, strings, number)
        path = self._cache_path(track, lang, style, number)
        image.convert("RGB").save(path, "JPEG", quality=88)
        self._prune()
        return path

    async def get(self, track: Track, lang: str = "ar", number: int = 0) -> Path | None:
        if not self.enabled:
            return None
        cached = self._cache_path(track, lang, self.style, number)
        if cached.exists():
            return cached
        try:
            return await asyncio.to_thread(self._render, track, lang, self.style, number)
        except Exception:
            log.exception("thumbnail failed")
            return None

    async def preview(self, track: Track, out_dir: Path, lang: str = "ar",
                      number: int = 0) -> dict[str, Path]:
        """ارسم كل الستايلات — بنستخدمها عشان نختار الشكل."""
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = {}
        for style in STYLES:
            target = out_dir / f"card-{style}.jpg"
            try:
                image = await asyncio.to_thread(self._render_style, track, lang, style, number)
                image.save(target, "JPEG", quality=90)
                paths[style] = target
            except Exception:
                log.exception("preview %s failed", style)
        return paths

    def _render_style(self, track: Track, lang: str, style: str, number: int):
        strings = i18n.for_lang(lang)
        builder = getattr(self, f"_style_{style}", self._style_classic)
        return builder(track, strings, number)
