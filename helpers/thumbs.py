"""كارت «بيتشغّل دلوقتي».

الفكرة: الغلاف الحقيقي للأغنية هو البطل. بنجيب الغلاف من ساوند كلاود،
ونستخدمه كصورة أساسية في الكارت، والنسخة المموّهة منه كخلفية. لو الأغنية
ملهاش غلاف، بنروح لستايل بديل مصمم (mono) مش تدرّج عشوائي.

تلات اتجاهات تصميم (STYLES) + بديل:

    cover   الغلاف دايرة على الشمال، خلفية مموّهة منه، نص على اليمين — الافتراضي
    split   الغلاف بيملا نص الكارت، والنص في لوحة لون جانبية
    hero    الغلاف في النص فوق، العنوان تحته، والخلفية مموّهة بشدة
    mono    البديل التلقائي لما مفيش غلاف: خلفية لون واحد وعلامة مصممة

عناصر مشتركة:
  * صورة صاحب الطلب دايرة صغيرة (44px) مع حلقة رقيقة — مش البطل
  * شريط تقدّم حقيقي (الوقت اللي فات / المدة) بلون مستخرج من الغلاف
  * هوية بصرية واحدة: عنوان bold، فنان رمادي، بيانات صغيرة

ثلاث حاجات لازم تعرفها قبل ما تعدّل:

  * العربي: لو Pillow متبني بـ Raqm بيعمل توصيل الحروف وترتيب الاتجاه
    لوحده، فبنبعتله النص زي ما هو مع direction="rtl". من غير Raqm بنعملها
    بـ arabic-reshaper + python-bidi. لو عملت الاتنين مع بعض، النص بيتقلب.
  * الخط: لازم خط فيه عربي ولاتيني مع بعض (DejaVuSans)، وإلا اللاتيني
    بيطلع مربعات.
  * الغلاف بيتنزّل مرة واحدة وبيتخزّن في cache/artwork. لو النت قطع أو
    الأغنية ملهاش غلاف، بنرجع لستايل mono تلقائيًا.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import urllib.request
from pathlib import Path

from helpers import i18n
from core.sources import Track, mmss

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 640, 360
MARGIN = 34
MAX_CACHE_FILES = 300
MAX_ARTWORK_BYTES = 4 * 1024 * 1024
AVATAR_SUPERSAMPLE = 4

FONT_REGULAR = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
)
FONT_BOLD = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
)

ARABIC_RANGES = (
    (0x0600, 0x06FF),
    (0x0750, 0x077F),
    (0x08A0, 0x08FF),
    (0xFB50, 0xFDFF),
    (0xFE70, 0xFEFF),
)

STYLES = ("portrait", "cover", "split", "hero")
FALLBACK_STYLE = "mono"

INK = (10, 11, 16)
TEXT = (245, 246, 250)
DIM = (166, 172, 188)
FAINT = (120, 126, 142)
DEFAULT_ACCENT = (96, 190, 255)


# ----------------------------------------------------------------------
# أدوات نصية
# ----------------------------------------------------------------------


def has_arabic(text: str) -> bool:
    return any(any(start <= ord(ch) <= end for start, end in ARABIC_RANGES) for ch in text)


def _font_has(path: str, char: str) -> bool:
    try:
        from PIL import ImageFont

        font = ImageFont.truetype(path, 24)
        missing = font.getmask("\ue000")
        probe = font.getmask(char)
        return (probe.size, bytes(probe)) != (missing.size, bytes(missing))
    except Exception:
        return False


def _first_usable(candidates: tuple[str, ...], preferred: str = "") -> str | None:
    for path in ((preferred,) if preferred else ()) + candidates:
        if Path(path).is_file() and _font_has(path, "A") and _font_has(path, "ب"):
            return path
    return None


def _mix(a, b, ratio: float):
    return tuple(int(a[i] + (b[i] - a[i]) * ratio) for i in range(3))


def _luminance(colour) -> float:
    r, g, b = colour[:3]
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


class Thumbnails:
    def __init__(self, cache_dir: Path, preferred_font: str = "",
                 avatar_path: Path | None = None, style: str = "cover") -> None:
        self._dir = cache_dir / "thumbs"
        self._art_dir = cache_dir / "artwork"
        for folder in (self._dir, self._art_dir):
            folder.mkdir(parents=True, exist_ok=True)

        self._regular = _first_usable(FONT_REGULAR, preferred_font)
        self._bold = _first_usable(FONT_BOLD, preferred_font)
        self._avatar_path = avatar_path or (cache_dir.parent / "assets" / "avatar.jpg")
        self._avatar_cache: dict[object, object] = {}
        self._art_cache: dict[str, object] = {}
        self.style = style if style in STYLES else "cover"
        self.enabled = bool(self._regular and self._bold) and self._pillow_ok()
        if not self.enabled:
            log.warning(i18n.default()("err.thumbs_disabled"))

    @staticmethod
    def _pillow_ok() -> bool:
        try:
            import PIL  # noqa: F401

            return True
        except Exception:
            return False

    def _font(self, size: int, bold: bool = False):
        from PIL import ImageFont

        return ImageFont.truetype(self._bold if bold else self._regular, size)

    # ---------- الكاش ----------

    def _cache_path(self, track: Track, lang: str, style: str, number: int, elapsed: int) -> Path:
        # التقدّم بيتغيّر مع الوقت، فبنقسّمه لفترات 20 ثانية عشان الكاش يشتغل
        key = (f"{track.title}|{track.requester_name}|{track.source}|{lang}|"
               f"{style}|{number}|{elapsed // 20}")
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
        return self._dir / f"{digest}.jpg"

    def _prune(self) -> None:
        files = sorted(self._dir.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
        for old in files[:-MAX_CACHE_FILES]:
            try:
                old.unlink()
            except OSError:
                pass

    # ---------- الغلاف ----------

    def _artwork_path(self, track: Track) -> Path | None:
        if not track.artwork:
            return None
        digest = hashlib.sha1(track.artwork.encode("utf-8")).hexdigest()[:16]
        return self._art_dir / f"{digest}.jpg"

    def _download_artwork(self, track: Track) -> Path | None:
        """بلوكينج: نزّل الغلاف مرة واحدة وخزّنه."""
        path = self._artwork_path(track)
        if path is None:
            return None
        if path.exists():
            return path

        try:
            request = urllib.request.Request(track.artwork, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=12) as response:
                data = response.read(MAX_ARTWORK_BYTES + 1)
        except Exception as exc:
            log.info("artwork fetch failed (%s)", type(exc).__name__)
            return None

        if len(data) > MAX_ARTWORK_BYTES or not data:
            return None

        # نتأكد إنه صورة فعلاً قبل ما نخزّنه
        from io import BytesIO

        from PIL import Image

        try:
            Image.open(BytesIO(data)).verify()
        except Exception:
            return None

        path.write_bytes(data)
        return path

    def _artwork(self, track: Track):
        """صورة الغلاف كـ PIL، أو None."""
        from PIL import Image

        path = self._artwork_path(track)
        if path is None:
            return None
        if path.name in self._art_cache:
            return self._art_cache[path.name]

        downloaded = self._download_artwork(track)
        if downloaded is None:
            return None

        try:
            image = Image.open(downloaded).convert("RGB")
        except Exception:
            return None
        self._art_cache[path.name] = image
        return image

    # ---------- الصورة الشخصية ----------

    def _avatar(self, size: int):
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

        width, height = source.size
        side = min(width, height)
        source = source.crop(((width - side) // 2, (height - side) // 2,
                              (width + side) // 2, (height + side) // 2))
        source = source.resize((big, big), Image.LANCZOS)

        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(big // 120))

        circle = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        circle.paste(source, (0, 0), mask)
        circle = circle.resize((size, size), Image.LANCZOS)

        self._avatar_cache[size] = circle
        return circle

    @staticmethod
    def _placeholder_avatar(size: int):
        from PIL import Image, ImageDraw

        image = Image.new("RGB", (size, size), (30, 34, 48))
        draw = ImageDraw.Draw(image)
        for y in range(size):
            draw.line([(0, y), (size, y)], fill=_mix((60, 90, 140), (120, 80, 180), y / size))

        unit = size / 100
        draw.ellipse((34 * unit, 64 * unit, 56 * unit, 80 * unit), fill=(250, 250, 255))
        draw.rounded_rectangle((53 * unit, 26 * unit, 58 * unit, 72 * unit),
                               radius=int(2 * unit), fill=(250, 250, 255))
        draw.polygon([(58 * unit, 26 * unit), (78 * unit, 34 * unit),
                      (78 * unit, 44 * unit), (58 * unit, 36 * unit)], fill=(250, 250, 255))
        return image

    def _draw_badge(self, image, right: int, bottom: int, size: int, accent) -> None:
        """صورة صاحب الطلب: دايرة صغيرة بحلقة رقيقة."""
        from PIL import ImageDraw

        circle = self._avatar(size)
        x = right - size
        y = bottom - size
        draw = ImageDraw.Draw(image)
        draw.ellipse((x - 2, y - 2, right + 2, bottom + 2),
                     outline=accent + (200,), width=2)
        image.paste(circle, (x, y), circle)

    # ---------- الألوان والخلفية ----------

    @staticmethod
    def _accent_from(art) -> tuple[int, int, int]:
        """أحسن لون من الغلاف: الأكتر تشبّعًا، وبعدها بنرفّع حدّته.

        متوسط الغلاف غالبًا أبيض أو رمادي، فبنختار من لوحة مصغّرة اللون اللي
        تشبّعه عالي وعدّاده مش قليل، وبعدين بنزوّد التشبّع شوية عشان يبان
        على خلفية غامقة.
        """
        if art is None:
            return DEFAULT_ACCENT
        try:
            small = art.resize((48, 48)).convert("RGB")
            palette = small.quantize(colors=8).convert("RGB").getcolors(48 * 48) or []
        except Exception:
            return DEFAULT_ACCENT

        best = None
        best_score = -1.0
        for count, colour in palette:
            high, low = max(colour), min(colour)
            saturation = 0 if high == 0 else (high - low) / high
            lightness = _luminance(colour)
            if saturation < 0.22 or lightness < 0.12:
                continue
            score = saturation * count ** 0.35 * (1 - abs(lightness - 0.55))
            if score > best_score:
                best_score = score
                best = colour
        if best is None:
            return DEFAULT_ACCENT

        # نرفّع التشبّع والإضاءة لحد مقروء على الغامق
        from colorsys import rgb_to_hsv, hsv_to_rgb

        h, sat, val = rgb_to_hsv(*[c / 255 for c in best])
        sat = max(sat, 0.58)
        val = min(0.96, max(val, 0.72))
        return tuple(int(round(c * 255)) for c in hsv_to_rgb(h, sat, val))

    def _blurred_backdrop(self, art, accent, blur: int = 26, darkness: float = 0.74,
                          tint_mix: float = 0.35):
        """الغلاف مموّه وغامق كخلفية كاملة، بلمسة من لون الاكسنت."""
        from PIL import Image, ImageDraw, ImageFilter

        if art is None:
            return self._flat_backdrop(accent)

        cover = self._cover(art, WIDTH, HEIGHT)
        backdrop = cover.filter(ImageFilter.GaussianBlur(blur))
        backdrop = Image.blend(backdrop, Image.new("RGB", backdrop.size, INK), darkness)
        # صبغة خفيفة من الاكسنت عشان الخلفية تبقى دافية مش رمادية ميّتة
        tint = _mix(INK, accent, 0.16)
        backdrop = Image.blend(backdrop, Image.new("RGB", backdrop.size, tint), tint_mix)

        # فينييت بسيط
        vignette = Image.new("L", (WIDTH, HEIGHT), 0)
        ImageDraw.Draw(vignette).ellipse(
            (-WIDTH * 0.2, -HEIGHT * 0.4, WIDTH * 1.2, HEIGHT * 1.4), fill=255)
        vignette = vignette.filter(ImageFilter.GaussianBlur(110))
        return Image.composite(backdrop, Image.new("RGB", backdrop.size, INK), vignette)

    @staticmethod
    def _flat_backdrop(accent):
        """خلفية لون واحد (mono): غامقة، وفيها هالة خفيفة من الاكسنت."""
        from PIL import Image, ImageDraw, ImageFilter

        image = Image.new("RGB", (WIDTH, HEIGHT), INK)
        glow = Image.new("RGB", (WIDTH, HEIGHT), INK)
        ImageDraw.Draw(glow).ellipse((-120, -140, WIDTH * 0.72, HEIGHT + 140),
                                     fill=_mix(INK, accent, 0.30))
        glow = glow.filter(ImageFilter.GaussianBlur(90))
        return Image.blend(image, glow, 0.55)

    @staticmethod
    def _cover(image, width: int, height: int):
        """قص الغلاف عشان يملا المقاس من غير تشويه."""
        from PIL import Image

        ratio = max(width / image.width, height / image.height)
        size = (max(1, int(image.width * ratio)), max(1, int(image.height * ratio)))
        resized = image.resize(size, Image.LANCZOS)
        left = (resized.width - width) // 2
        top = (resized.height - height) // 2
        return resized.crop((left, top, left + width, top + height))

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
        """تقسيم النص على سطور. النقط بتحصل بس لو فيه كلام ما اتكتبش فعلًا."""
        words = text.split()
        lines: list[str] = []
        line = ""
        dropped = False
        for word in words:
            candidate = f"{line} {word}".strip()
            if self._measure(draw, candidate, font) <= max_width or not line:
                line = candidate
            else:
                lines.append(line)
                line = word
                if len(lines) == max_lines:
                    dropped = True
                    break
        if line and len(lines) < max_lines:
            lines.append(line)
        if dropped and lines:
            last = lines[-1]
            if self._measure(draw, last + "…", font) <= max_width:
                lines[-1] = last + "…"
        return lines

    def _write(self, draw, x: float, y: float, text: str, font, fill, anchor: str) -> None:
        shaped, direction = self._shape(text)
        draw.text((x, y), shaped, font=font, fill=fill, anchor=anchor, direction=direction)

    # ---------- شريط التقدّم ----------

    def _progress(self, draw, x: int, y: int, width: int, elapsed: int, total: int,
                  accent, right_to_left: bool = False) -> None:
        """شريط رفيع + الوقت اللي فات والمدة."""
        bar_height = 4
        draw.rounded_rectangle((x, y, x + width, y + bar_height), radius=2,
                               fill=(255, 255, 255, 30))

        if total > 0:
            ratio = min(1.0, max(0.0, elapsed / total))
            filled = int(width * ratio)
            if filled > 2:
                start = x + width - filled if right_to_left else x
                draw.rounded_rectangle((start, y, start + filled, y + bar_height),
                                       radius=2, fill=accent)
                # نقطة ضوء في آخر الشريط عشان الحركة تبان
                cap = start if right_to_left else start + filled
                draw.ellipse((cap - 4, y + bar_height / 2 - 4,
                              cap + 4, y + bar_height / 2 + 4),
                             fill=_mix(accent, (255, 255, 255), 0.55))

        small = self._font(13)
        if total > 0:
            left_label, right_label = mmss(elapsed), mmss(total)
        else:
            left_label, right_label = "", "LIVE"

        if right_to_left:
            self._write(draw, x + width, y + 12, right_label, small, DIM, "ra")
            if left_label:
                self._write(draw, x, y + 12, left_label, small, DIM, "la")
        else:
            self._write(draw, x, y + 12, left_label, small, DIM, "la")
            self._write(draw, x + width, y + 12, right_label, small, DIM, "ra")

    def _shadowed_disc(self, art, size: int, radius: int = 16):
        """الغلاف الحقيقي، بحواف مدوّرة وظل خفيف."""
        from PIL import Image, ImageDraw, ImageFilter

        disc = self._cover(art, size, size).convert("RGB")
        mask = Image.new("L", (size * 2, size * 2), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, size * 2 - 1, size * 2 - 1), radius=radius * 2, fill=255)
        mask = mask.resize((size, size), Image.LANCZOS)

        shadow = Image.new("RGBA", (size + 40, size + 40), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle(
            (20, 24, size + 20, size + 20), radius=radius, fill=(0, 0, 0, 120))
        shadow = shadow.filter(ImageFilter.GaussianBlur(14))

        out = Image.new("RGBA", (size + 40, size + 40), (0, 0, 0, 0))
        out.paste(shadow, (0, 0), shadow)
        layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        layer.paste(disc, (0, 0), mask)
        out.paste(layer, (20, 20), layer)
        return out, mask

    # ---------- الاتجاهات ----------

    def _requester_row(self, image, right: int, bottom: int, badge: int, accent,
                       name: str) -> None:
        """صورة صاحب الطلب + اسمه، في الركن."""
        from PIL import ImageDraw

        self._draw_badge(image, right, bottom, badge, accent)
        draw = ImageDraw.Draw(image)
        self._write(draw, right - badge - 12, bottom - badge + 12, name,
                    self._font(15), DIM, "ra")

    def _portrait_disc(self, size: int):
        """الصورة كلها جوّه الدايرة، والحواف المتبقية نسخة مموّهة منها.

        «contain» مش «cover»: مفيش أي جزء من الصورة بيتقص. المربع بيتحط
        جوّه الدايرة بأطرافه لامسة الحد، والباقي من الدايرة بيتغطّى بنسخة
        مموّهة وغامقة من نفس الصورة عشان تفضل مليانة.
        """
        from PIL import Image, ImageDraw, ImageFilter

        key = ("disc", size)
        if key in self._avatar_cache:
            return self._avatar_cache[key]

        source = None
        if self._avatar_path and Path(self._avatar_path).is_file():
            try:
                source = Image.open(self._avatar_path).convert("RGB")
            except Exception:
                source = None

        if source is None:
            disc = self._placeholder_avatar(size)
            self._avatar_cache[key] = disc
            return disc

        # 1) خلفية الدايرة: نفس الصورة مموّهة وغامقة
        backdrop = self._cover(source, size, size).filter(ImageFilter.GaussianBlur(14))
        backdrop = Image.blend(backdrop, Image.new("RGB", (size, size), INK), 0.45)
        circle_mask = Image.new("L", (size * 4, size * 4), 0)
        ImageDraw.Draw(circle_mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
        circle_mask = circle_mask.resize((size, size), Image.LANCZOS)

        disc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        disc.paste(backdrop, (0, 0), circle_mask)

        # 2) الصورة كاملة في النص: أطراف المربع لامسة الدايرة
        side = max(1, int(size / (2 ** 0.5)))
        photo = source.resize((side, side), Image.LANCZOS)
        offset = (size - side) // 2
        square_mask = Image.new("L", (side * 2, side * 2), 0)
        ImageDraw.Draw(square_mask).rounded_rectangle((0, 0, side * 2 - 1, side * 2 - 1),
                                                      radius=side // 12, fill=255)
        square_mask = square_mask.resize((side, side), Image.LANCZOS)
        disc.paste(photo, (offset, offset), square_mask)

        self._avatar_cache[key] = disc
        return disc

    def _dir_portrait(self, track, strings, accent, art, number, elapsed):
        """الغلاف مموّه كخلفية كاملة، وصورة صاحب البوت هي الدايرة الكبيرة.

        ده الاتجاه الافتراضي: الخلفية بتقول إيه الأغنية، والصورة بتقول مين
        صاحب البوت، والغلاف نفسه بيفضل صغير في الركن عشان الأغنية تفضل معروفة.
        """
        from PIL import Image, ImageDraw, ImageFilter

        image = self._blurred_backdrop(art, accent, blur=42, darkness=0.76, tint_mix=0.18)
        draw = ImageDraw.Draw(image)

        circle = 200
        cx, cy = MARGIN, 56

        # ظل خفيف تحت الصورة عشان تطفو على الخلفية
        shadow = Image.new("RGBA", (circle + 40, circle + 40), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).ellipse((20, 26, circle + 20, circle + 20),
                                       fill=(0, 0, 0, 150))
        shadow = shadow.filter(ImageFilter.GaussianBlur(16))
        image.paste(shadow, (cx - 20, cy - 20), shadow)

        avatar = self._portrait_disc(circle)
        image.paste(avatar, (cx, cy), avatar)
        draw = ImageDraw.Draw(image)
        draw.ellipse((cx - 2, cy - 2, cx + circle + 2, cy + circle + 2),
                     outline=accent + (170,), width=2)

        # الغلاف صغير في الركن، عشان الأغنية تفضل معروفة
        thumb = 60
        ty = HEIGHT - MARGIN - thumb + 4
        if art is not None:
            square, _ = self._shadowed_disc(art, thumb, radius=10)
            image.paste(square, (MARGIN - 20, ty - 20), square)
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((MARGIN - 1, ty - 1, MARGIN + thumb + 1, ty + thumb + 1),
                                   radius=10, outline=(255, 255, 255, 60), width=1)
        else:
            self._mono_mark(image, MARGIN, ty, thumb, accent)
            draw = ImageDraw.Draw(image)

        right = WIDTH - MARGIN
        column = right - (MARGIN + circle + 32)
        self._write(draw, right, MARGIN, strings("card.now"), self._font(13, bold=True),
                    accent, "ra")

        title_font = self._font(34, bold=True)
        artist, title = track.artist_title
        lines = self._wrap(draw, title, title_font, column, 2)
        block = len(lines) * 42 + (30 if artist else 0)
        y = 66 + max(0, (172 - block) // 2)
        for line in lines:
            self._write(draw, right, y, line, title_font, TEXT, "ra")
            y += 42
        if artist:
            self._write(draw, right, y + 2, artist, self._font(18), DIM, "ra")

        self._progress(draw, MARGIN + circle + 32, 226, column, elapsed,
                       track.duration, accent)

        # صاحب الطلب: اسم في سطر البيانات، من غير صورة
        self._write(draw, right, HEIGHT - MARGIN - 12,
                    track.requester_name or strings("common.unknown_user"),
                    self._font(15), DIM, "ra")
        if number:
            self._write(draw, MARGIN + thumb + 14, ty + thumb - 4, f"#{number}",
                        self._font(13), FAINT, "la")
        return image

    def _dir_cover(self, track, strings, accent, art, number, elapsed):
        """الغلاف دايرة على الشمال، خلفية مموّهة منه، النص على اليمين."""
        from PIL import Image, ImageDraw

        image = self._blurred_backdrop(art, accent)
        draw = ImageDraw.Draw(image)

        disc_size = 208
        if art is not None:
            disc, _ = self._shadowed_disc(art, disc_size, radius=18)
            image.paste(disc, (MARGIN - 20, (HEIGHT - disc_size) // 2 - 20), disc)
        else:
            self._mono_mark(image, MARGIN, (HEIGHT - disc_size) // 2, disc_size, accent)
        draw = ImageDraw.Draw(image)

        right = WIDTH - MARGIN
        column = right - (MARGIN + disc_size + 28)
        self._write(draw, right, MARGIN, strings("card.now"), self._font(13, bold=True),
                    accent, "ra")

        title_font = self._font(34, bold=True)
        artist, title = track.artist_title
        lines = self._wrap(draw, title, title_font, column, 2)
        block = len(lines) * 42 + (30 if artist else 0)
        y = 66 + max(0, (172 - block) // 2)
        for line in lines:
            self._write(draw, right, y, line, title_font, TEXT, "ra")
            y += 42
        if artist:
            self._write(draw, right, y + 2, artist, self._font(18), DIM, "ra")

        self._progress(draw, MARGIN + disc_size + 28, 226, column, elapsed,
                       track.duration, accent)

        self._requester_row(image, right, HEIGHT - MARGIN + 6, 44, accent,
                            track.requester_name or strings("common.unknown_user"))
        draw = ImageDraw.Draw(image)
        if number:
            self._write(draw, MARGIN, HEIGHT - MARGIN - 12, f"#{number}",
                        self._font(13), FAINT, "la")
        return image

    def _dir_split(self, track, strings, accent, art, number, elapsed):
        """الغلاف بيملا نص الكارت، والنص في لوحة لون جانبية."""
        from PIL import Image, ImageDraw

        panel_width = 300
        panel_x = WIDTH - panel_width
        image = Image.new("RGB", (WIDTH, HEIGHT), INK)
        draw = ImageDraw.Draw(image)

        if art is not None:
            image.paste(self._cover(art, WIDTH - panel_width, HEIGHT), (0, 0))
        else:
            self._mono_mark(image, 0, 0, WIDTH - panel_width, accent, full=True)

        # لوحة النص على اليمين (RTL)، بلون غامق مايل للاكسنت
        draw.rectangle((panel_x, 0, WIDTH, HEIGHT), fill=_mix(INK, accent, 0.07))
        draw.rectangle((panel_x, 0, panel_x + 3, HEIGHT), fill=accent)
        draw = ImageDraw.Draw(image)

        right = WIDTH - MARGIN
        column = panel_width - MARGIN * 2
        self._write(draw, right, MARGIN + 6, strings("card.now"),
                    self._font(13, bold=True), accent, "ra")

        title_font = self._font(30, bold=True)
        artist, title = track.artist_title
        lines = self._wrap(draw, title, title_font, column, 3)
        block = len(lines) * 38 + (28 if artist else 0)
        y = 80 + max(0, (130 - block) // 2)
        for line in lines:
            self._write(draw, right, y, line, title_font, TEXT, "ra")
            y += 38
        if artist:
            self._write(draw, right, y + 4, artist, self._font(17), DIM, "ra")

        self._progress(draw, panel_x + MARGIN, 226, column, elapsed, track.duration,
                       accent)

        self._requester_row(image, right, HEIGHT - MARGIN + 6, 44, accent,
                            track.requester_name or strings("common.unknown_user"))
        draw = ImageDraw.Draw(image)
        if number:
            self._write(draw, panel_x + MARGIN, MARGIN + 6, f"#{number}",
                        self._font(13), FAINT, "la")
        return image

    def _dir_hero(self, track, strings, accent, art, number, elapsed):
        """الغلاف في النص فوق، والعنوان تحته. الخلفية نسخة مموّهة بشدة منه."""
        from PIL import Image, ImageDraw

        image = self._blurred_backdrop(art, accent, blur=34, darkness=0.82)
        draw = ImageDraw.Draw(image)

        disc_size = 128
        disc_x = (WIDTH - disc_size) // 2
        disc_y = 36
        if art is not None:
            disc, _ = self._shadowed_disc(art, disc_size, radius=14)
            image.paste(disc, (disc_x - 20, disc_y - 20), disc)
        else:
            self._mono_mark(image, disc_x, disc_y, disc_size, accent)
        draw = ImageDraw.Draw(image)

        self._write(draw, WIDTH // 2, disc_y + disc_size + 14, strings("card.now"),
                    self._font(12, bold=True), accent, "ma")

        title_font = self._font(30, bold=True)
        artist, title = track.artist_title
        title = self._wrap(draw, title, title_font, WIDTH - MARGIN * 2 - 40, 1)[0]
        y = disc_y + disc_size + 36
        self._write(draw, WIDTH // 2, y, title, title_font, TEXT, "ma")
        y += 38
        if artist:
            self._write(draw, WIDTH // 2, y, artist, self._font(16), DIM, "ma")

        bar_width = 400
        self._progress(draw, (WIDTH - bar_width) // 2, 274, bar_width, elapsed,
                       track.duration, accent)

        # صاحب الطلب في النص تحت
        name = track.requester_name or strings("common.unknown_user")
        badge = 34
        font = self._font(15)
        name_w = int(self._measure(draw, name, font))
        start = (WIDTH - (badge + 10 + name_w)) // 2
        self._draw_badge(image, start + name_w + 10 + badge, 314 + badge, badge, accent)
        draw = ImageDraw.Draw(image)
        self._write(draw, start, 314 + 9, name, font, DIM, "la")
        if number:
            self._write(draw, WIDTH - MARGIN, 314 + 9, f"#{number}",
                        self._font(13), FAINT, "ra")
        return image

    def _dir_mono(self, track, strings, accent, art, number, elapsed):
        """البديل لما مفيش غلاف: خلفية لون واحد وعلامة مصممة."""
        from PIL import Image, ImageDraw

        image = self._flat_backdrop(accent)
        draw = ImageDraw.Draw(image)

        disc_size = 208
        if art is not None:
            disc, _ = self._shadowed_disc(art, disc_size, radius=18)
            image.paste(disc, (MARGIN - 20, (HEIGHT - disc_size) // 2 - 20), disc)
        else:
            self._mono_mark(image, MARGIN, (HEIGHT - disc_size) // 2, disc_size, accent)
        draw = ImageDraw.Draw(image)

        right = WIDTH - MARGIN
        column = right - (MARGIN + disc_size + 28)
        self._write(draw, right, MARGIN, strings("card.now"), self._font(13, bold=True),
                    accent, "ra")

        title_font = self._font(34, bold=True)
        artist, title = track.artist_title
        lines = self._wrap(draw, title, title_font, column, 2)
        block = len(lines) * 42 + (30 if artist else 0)
        y = 66 + max(0, (172 - block) // 2)
        for line in lines:
            self._write(draw, right, y, line, title_font, TEXT, "ra")
            y += 42
        if artist:
            self._write(draw, right, y + 2, artist, self._font(18), DIM, "ra")

        self._progress(draw, MARGIN + disc_size + 28, 226, column, elapsed,
                       track.duration, accent)

        self._requester_row(image, right, HEIGHT - MARGIN + 6, 44, accent,
                            track.requester_name or strings("common.unknown_user"))
        draw = ImageDraw.Draw(image)
        if number:
            self._write(draw, MARGIN, HEIGHT - MARGIN - 12, f"#{number}",
                        self._font(13), FAINT, "la")
        return image

    def _mono_mark(self, image, x: int, y: int, size: int, accent, full: bool = False) -> None:
        """بديل الغلاف: مربع فيه أول حرف من الأغنية، بلون الاكسنت."""
        from PIL import ImageDraw

        draw = ImageDraw.Draw(image)
        if full:
            draw.rectangle((x, y, x + size, y + HEIGHT), fill=_mix(INK, accent, 0.18))
            centre = (x + size // 2, HEIGHT // 2)
        else:
            draw.rounded_rectangle((x, y, x + size, y + size), radius=18,
                                   fill=_mix(INK, accent, 0.22))
            centre = (x + size // 2, y + size // 2)

        glyph = "♪"
        font = self._font(int(size * 0.42), bold=True)
        self._write(draw, centre[0], centre[1], glyph, font, _mix(accent, (255, 255, 255), 0.25), "mm")

    # ---------- الرسم ----------

    def _build(self, track: Track, lang: str, style: str, number: int, elapsed: int):
        strings = i18n.for_lang(lang)
        art = self._artwork(track)
        if art is None and style != FALLBACK_STYLE:
            style = FALLBACK_STYLE  # مفيش غلاف: نروح للستايل المصمم
        accent = self._accent_from(art)
        builder = {
            "portrait": self._dir_portrait,
            "cover": self._dir_cover,
            "split": self._dir_split,
            "hero": self._dir_hero,
            "mono": self._dir_mono,
        }[style]
        return builder(track, strings, accent, art, number, elapsed)

    def _render(self, track: Track, lang: str, style: str, number: int, elapsed: int) -> Path:
        image = self._build(track, lang, style, number, elapsed)
        path = self._cache_path(track, lang, style, number, elapsed)
        image.convert("RGB").save(path, "JPEG", quality=90)
        self._prune()
        return path

    async def get(self, track: Track, lang: str = "ar", number: int = 0,
                  elapsed: int = 0) -> Path | None:
        if not self.enabled:
            return None
        cached = self._cache_path(track, lang, self.style, number, elapsed)
        if cached.exists():
            return cached
        try:
            return await asyncio.to_thread(self._render, track, lang, self.style, number, elapsed)
        except Exception:
            log.exception("card render failed")
            return None

    async def preview(self, track: Track, out_dir: Path, lang: str = "ar",
                      number: int = 0, elapsed: int = 0) -> dict[str, Path]:
        """ارسم كل الاتجاهات — بنستخدمها عشان نختار."""
        out_dir.mkdir(parents=True, exist_ok=True)
        paths: dict[str, Path] = {}
        for style in STYLES:
            target = out_dir / f"card-{style}.jpg"
            try:
                image = await asyncio.to_thread(self._build, track, lang, style, number, elapsed)
                image.convert("RGB").save(target, "JPEG", quality=92)
                paths[style] = target
            except Exception:
                log.exception("preview %s failed", style)
        return paths
