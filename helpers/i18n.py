"""تحميل اللغات.

كل النصوص في `strings/`، ملف لكل لغة. الملف ده طبقة فوقها: بيدوّر اللغة
ويجيب النص، ولو المفتاح ناقص بيرجع للعربي، ولو ناقص في الاتنين بيرجّع
المفتاح نفسه (عشان تشوفه في الشات وتعرف إنه ناقص، بدل ما البوت يقع).

إضافة لغة جديدة = ملف في `strings/` + سطر في `strings.LANGUAGES`. خلاص.
"""

from __future__ import annotations

import strings as catalog_module
from strings import get_string

DEFAULT = catalog_module.DEFAULT

# سطر واحد لكل لغة، مصدره strings/__init__.py
AVAILABLE: dict[str, str] = {code: f"strings.{code}" for code in catalog_module.codes()}

_cache: dict[str, dict[str, str]] = {}


class LocalizedError(RuntimeError):
    """خطأ بيحمل مفتاح ترجمة بدل نص جاهز.

    السبب: الملف اللي بيرمي الخطأ (sources مثلًا) مش عارف لغة الشات،
    فبيقول «إيه اللي حصل» بمفتاح، واللي عنده لغة الشات هو اللي يترجمه.
    """

    def __init__(self, key: str, **params) -> None:
        self.key = key
        self.params = params
        super().__init__(key)


def codes() -> list[str]:
    return list(AVAILABLE)


def name(code: str) -> str:
    """الاسم اللي بيتعرض للمستخدم، زي «العربية»."""
    return catalog_module.name(normalise(code))


def normalise(code: str | None) -> str:
    """نقبل ar و ar-EG و AR، وأي حاجة غريبة ترجع للافتراضي."""
    if not code:
        return DEFAULT
    short = code.strip().lower().replace("_", "-").split("-")[0]
    return short if short in AVAILABLE else DEFAULT


def catalog(code: str) -> dict[str, str]:
    """قاموس اللغة، مدموج فوق العربي عشان أي مفتاح ناقص يبان."""
    code = normalise(code)
    if code not in _cache:
        base = _load(DEFAULT)
        if code == DEFAULT:
            _cache[code] = dict(base)
        else:
            merged = dict(base)
            merged.update(_load(code))
            _cache[code] = merged
    return _cache[code]


def _load(code: str) -> dict[str, str]:
    """قاموس اللغة من strings/."""
    return dict(getattr(catalog_module.module(code), "STRINGS", {}))


class Strings:
    """الكائن اللي الهاندلرز بينادوه: s("play.searching")."""

    def __init__(self, code: str) -> None:
        self.code = normalise(code)
        self._data = catalog(self.code)

    def __call__(self, key: str, **params) -> str:
        text = self._data.get(key)
        if text is None:
            text = catalog(DEFAULT).get(key, key)
        if not params:
            return text
        try:
            return text.format(**params)
        except (KeyError, IndexError):
            # مكان غلط في النص، منرميش البوت عشانه
            return text


def for_lang(code: str | None) -> Strings:
    return Strings(code or DEFAULT)


def default() -> Strings:
    return Strings(DEFAULT)
