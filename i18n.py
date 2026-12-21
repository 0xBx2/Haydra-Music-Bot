"""تحميل اللغات.

كل النصوص في `locales/`. الملف ده بيدوّر اللغة ويجيب النص، ولو المفتاح
ناقص بيرجع للعربي، ولو ناقص في الاتنين بيرجّع المفتاح نفسه (عشان تشوفه
في الشات وتعرف إنه ناقص، بدل ما البوت يقع).

إضافة لغة جديدة = ملف في locales/ + سطر في AVAILABLE. خلاص.
"""

from __future__ import annotations

from importlib import import_module

DEFAULT = "ar"

# سطر واحد لكل لغة
AVAILABLE: dict[str, str] = {
    "ar": "locales.ar",
    "en": "locales.en",
}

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
    module = import_module(AVAILABLE.get(code, AVAILABLE[DEFAULT]))
    return getattr(module, "NAME", code)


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
    module = import_module(AVAILABLE[code])
    return dict(module.STRINGS)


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
