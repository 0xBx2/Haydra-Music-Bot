"""كل نصوص البوت، ملف لكل لغة.

شكلهم زي بوتات الموسيقى التانية: `strings/ar.py` و `strings/en.py`، كل ملف
فيه قاموس `STRINGS` واحد ومفتاح `NAME`، مقسّم نفس الأقسام:

    commands, playback, sources, queue, control, nowplaying, votes,
    settings, playlists, permissions, admin, radio, cards, errors, buttons

إضافة لغة = ملف جديد في `strings/` + سطر في `LANGUAGES` تحت. خلاص.
مفيش أي نص مكتوب في كود البوت نفسه — كل حاجة بتتطلب من هنا.
"""

from __future__ import annotations

from . import ar, de, en, es, fa, fr, hi, id, ru, tr

DEFAULT = "ar"

# سطر واحد لكل لغة
LANGUAGES: dict[str, object] = {
    "ar": ar,
    "en": en,
    "fr": fr,
    "es": es,
    "de": de,
    "ru": ru,
    "tr": tr,
    "hi": hi,
    "id": id,
    "fa": fa,
}


def codes() -> list[str]:
    return list(LANGUAGES)


def module(lang: str | None):
    """موديول اللغة، والافتراضي لو الكود مش معروف."""
    return LANGUAGES.get(lang or DEFAULT) or LANGUAGES[DEFAULT]


def get_string(lang: str, key: str, default: str | None = None) -> str | None:
    """النص من اللغة دي. None لو المفتاح مش موجود، عشان اللي ينادي يقرر."""
    table = getattr(module(lang), "STRINGS", {})
    return table.get(key, default)


def name(lang: str | None) -> str:
    return getattr(module(lang), "NAME", lang or DEFAULT)
