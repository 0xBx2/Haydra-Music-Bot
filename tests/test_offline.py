"""اختبارات offline للطبقات اللي مش محتاجة تليجرام ولا فويس شات حقيقي.

شغّلها: python tests/test_offline.py
"""

from __future__ import annotations

import asyncio
import pathlib
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from pyrogram import Client, enums

from helpers import i18n
from core import sources
from core import storage
from core.calls import VoiceChat
from config import Config
from helpers.context import Ctx
from plugins import register_all
from helpers.permissions import Permissions
from core.player import Player
from core.playqueue import ChatQueue
from core.sources import Candidate, Track
from core.storage import Storage
from helpers.thumbs import Thumbnails

ar = i18n.for_lang("ar")

PASS, FAIL = "✅", "❌"
failures = []


def check(name: str, condition: bool, extra: str = "") -> None:
    print(f"{PASS if condition else FAIL} {name}{(' — ' + extra) if extra and not condition else ''}")
    if not condition:
        failures.append(name)


# ---------- بدائل بسيطة ----------


class FakeBot:
    def __init__(self) -> None:
        self.messages: list[tuple[int, str]] = []
        self.photos: list[tuple[int, str]] = []

    async def send_message(self, chat_id, text, **kwargs):
        self.messages.append((chat_id, text))

    async def send_photo(self, chat_id, photo=None, caption=None, **kwargs):
        self.photos.append((chat_id, caption))

    async def get_chat_member(self, chat_id, user_id):
        status = (
            enums.ChatMemberStatus.ADMINISTRATOR
            if user_id == 1
            else enums.ChatMemberStatus.MEMBER
        )
        return types.SimpleNamespace(status=status)


class FakeVoice:
    def __init__(self) -> None:
        self.played: list[tuple[int, str]] = []
        self.joined: set[int] = set()
        self.left: list[int] = []
        self.listeners = 3

    async def play(self, chat_id, target):
        self.played.append((chat_id, target))
        self.joined.add(chat_id)

    async def leave(self, chat_id):
        self.joined.discard(chat_id)
        self.left.append(chat_id)
        return True

    async def is_connected(self, chat_id):
        return chat_id in self.joined

    async def pause(self, chat_id):
        return chat_id in self.joined

    async def resume(self, chat_id):
        return chat_id in self.joined

    async def participant_count(self, chat_id):
        return self.listeners


def make_config(tmp: pathlib.Path) -> Config:
    return Config(
        api_id=1,
        api_hash="x",
        bot_token="1:x",
        session_string="x",
        owner_id=999,
        download_dir=tmp / "downloads",
        cache_dir=tmp / "cache",
        max_track_seconds=900,
        telegram_max_mb=60,
        mongodb_uri=None,
    )


def track(name: str) -> Track:
    return Track(title=name, target=f"/tmp/{name}.m4a", source="file", duration=200,
                 requester_id=5, requester_name="حمزة")


# ---------- 1) الطابور ----------


def test_queue() -> None:
    print("\n— الطابور —")
    q = ChatQueue()
    check("طابور فاضي", q.is_empty() and q.current() is None)

    q.add(track("a"))
    q.add(track("b"))
    check("الإضافة بترجّع المكان", q.add(track("c")) == 3)
    check("البداية من غير تشغيل", q.current() is None)

    check("أول advance", q.advance(finished=False).title == "a")
    check("اللي بعده", q.advance(finished=False).title == "b")
    check("آخر واحد", q.advance(finished=False).title == "c")
    check("بعد الآخر = None", q.advance(finished=False) is None)

    # loop one
    q2 = ChatQueue()
    q2.add(track("x"))
    q2.add(track("y"))
    q2.advance(finished=False)
    q2.loop = "one"
    check("loop one + خلص = نفس التراك", q2.advance(finished=True).title == "x")
    check("loop one + تخطي = اللي بعده", q2.advance(finished=False).title == "y")

    # loop all
    q3 = ChatQueue()
    q3.add(track("1"))
    q3.add(track("2"))
    q3.loop = "all"
    q3.advance(finished=False)
    q3.advance(finished=False)
    check("loop all بيرجع للأول", q3.advance(finished=True).title == "1")

    # clear / shuffle
    q4 = ChatQueue()
    for name in "abcd":
        q4.add(track(name))
    q4.advance(finished=False)
    before = q4.tracks[0]
    q4.shuffle()
    check("الخلط مابيلمسش اللي شغال", q4.tracks[0] is before)
    check("الخلط بيرجّع نفس العدد", q4.total() == 4)
    check("التفريغ بيرجّع العدد", q4.clear() == 4 and q4.is_empty())


# ---------- 2) التخزين ----------


async def test_storage(tmp: pathlib.Path) -> Storage:
    print("\n— التخزين (ذاكرة) —")
    store = Storage(None)
    check("الاتصال بيرجع False من غير لينك", await store.connect() is False)
    check("الباك-إند", store.backend() == "الذاكرة")

    settings = await store.get_settings(-100)
    check("الإعدادات الافتراضية", settings["max_duration_min"] == 15 and settings["vote_percent"] == 60)

    await store.update_settings(-100, vote_percent=75)
    settings = await store.get_settings(-100)
    check("التحديث بيحفظ", settings["vote_percent"] == 75)
    check("التحديث مابيمسحش الباقي", settings["max_duration_min"] == 15)

    await store.bump_plays(-100, "أغنية")
    await store.bump_plays(-100, "أغنية")
    chat = await store.get_chat(-100)
    check("عدّاد التشغيل", chat["plays"] == 2)

    await store.add_sudo(42, "Ali")
    check("سودو", 42 in await store.list_sudo())
    check("شيل السودو", await store.remove_sudo(42) is True)
    check("شيل اللي مش موجود", await store.remove_sudo(42) is False)

    await store.save_playlist(-100, "روقان", [track("a"), track("b")])
    loaded = await store.get_playlist(-100, "روقان")
    check("البلاي ليست رجعت", loaded is not None and len(loaded) == 2)
    check("الاسم مش حساس للحالة", await store.get_playlist(-100, "روقان") is not None)
    check("قائمة البلاي ليستات", (await store.list_playlists(-100))[0][1] == 2)
    check("مسح بلاي ليست", await store.delete_playlist(-100, "روقان") is True)
    check("مسح تاني = False", await store.delete_playlist(-100, "روقان") is False)

    counts = await store.counts()
    check("عدّادات", counts["chats"] == 1 and counts["sudoers"] == 0)
    return store


# ---------- 3) المشغّل ----------


async def test_player(tmp: pathlib.Path, store: Storage) -> None:
    print("\n— المشغّل —")
    cfg = make_config(tmp)
    bot, voice = FakeBot(), FakeVoice()
    thumbs = Thumbnails(cfg.cache_dir)
    player = Player(bot, voice, store, thumbs, cfg)  # type: ignore[arg-type]
    chat = -1001

    position = await player.enqueue(chat, track("one"))
    check("أول تراك بيبدأ فوراً", position == 1 and voice.played[0][1].endswith("one.m4a"))
    check("الكارت اتبعت", len(bot.photos) == 1 or len(bot.messages) == 1)

    position = await player.enqueue(chat, track("two"))
    check("التاني بيستنى", position == 2 and len(voice.played) == 1)

    await player.on_finished(chat)
    check("النهاية بتشغّل اللي بعده", voice.played[-1][1].endswith("two.m4a"))

    await player.on_finished(chat)
    check("النهاية بتطلع من الكول", chat in voice.left)
    check("رسالة انتهاء الطابور", any(i18n.for_lang("ar")("queue.ended") == m[1] for m in bot.messages))

    # تخطي
    await player.enqueue(chat, track("three"))
    await player.enqueue(chat, track("four"))
    check("التخطي شغّل التالي", await player.skip(chat) is True and voice.played[-1][1].endswith("four.m4a"))

    # تصويت: 3 في الكول -> 2 مستمعين -> 60% = 2 أصوات
    await player.enqueue(chat, track("five"))
    first = await player.vote_skip(chat, 11)
    check("أول صوت", first.status == "added" and first.needed == 2, f"{first}")
    twice = await player.vote_skip(chat, 11)
    check("نفس الشخص مايتحسبش مرتين", twice.status == "already")
    second = await player.vote_skip(chat, 12)
    check("التاني بيوصّل للنسبة", second.status == "passed", f"{second}")

    await store.update_settings(chat, vote_skip=False)
    disabled = await player.vote_skip(chat, 13)
    check("التصويت المقفول", disabled.status == "disabled")

    # وقف
    await player.enqueue(chat, track("six"))
    check("الوقف بينضّف الطابور", await player.stop(chat) is True and player.queue(chat).is_empty())

    print("\n— الصلاحيات —")
    perms = Permissions(bot, store, owner_id=999, extra_sudo=[77])  # type: ignore[arg-type]
    check("المالك", perms.is_owner(999) is True)
    check("السودو من الإعداد", await perms.is_sudo(77) is True)
    check("مشرف الجروب", await perms.is_chat_admin(chat, 1) is True)
    check("عضو عادي مش مشرف", await perms.is_chat_admin(chat, 2) is False)
    check("العضو العادي مايتحكمش", await perms.can_control(chat, 2) is False)
    check("المشرف يتحكم", await perms.can_control(chat, 1) is True)


# ---------- 4) التسجيل ----------


def test_wiring(tmp: pathlib.Path) -> Client:
    print("\n— توصيل الأوامر —")
    cfg = make_config(tmp)
    bot_client = Client("bot", api_id=1, api_hash="x", bot_token="1:x")
    assistant = Client("assistant", api_id=1, api_hash="x", in_memory=True)
    store = Storage(None)
    voice = FakeVoice()
    thumbs = Thumbnails(cfg.cache_dir)
    player = Player(FakeBot(), voice, store, thumbs, cfg)  # type: ignore[arg-type]
    perms = Permissions(bot_client, store, cfg.owner_id, cfg.sudo_ids)

    ctx = Ctx(bot=bot_client, assistant=assistant, config=cfg, store=store,
              voice=voice, player=player, perms=perms, thumbs=thumbs)  # type: ignore[arg-type]
    register_all(ctx)

    names = {h.callback.__name__ for g in bot_client.dispatcher.groups.values() for h in g}
    expected = {"start", "help_command", "chat_id", "play", "pick", "radio", "station",
                "skip", "voteskip", "pause", "resume", "stop", "show_queue",
                "now_playing", "loop", "shuffle", "clear", "show_settings", "set_max",
                "set_vote", "set_source", "save", "list_playlists", "load", "delete",
                "add_sudo", "del_sudo", "list_sudo", "stats"}
    missing = expected - names
    check("كل الأوامر متسجلة", not missing, f"ناقص: {missing}")
    print(f"   عدد الهاندلرز: {len(names)}")
    return bot_client



# ---------- 6) اللغات ----------


def test_i18n() -> None:
    print("\n— اللغات —")
    from strings import ar, en
    import strings as strings_pkg

    expected = ["ar", "en", "fr", "es", "de", "ru", "tr", "hi", "id", "fa"]
    check("strings: عشر لغات مسجلين", strings_pkg.codes() == expected, str(strings_pkg.codes()))

    base = set(ar.STRINGS)
    for code in expected:
        module = strings_pkg.module(code)
        table = set(getattr(module, "STRINGS", {}))
        missing = sorted(base - table)
        extra = sorted(table - base)
        check(f"مفاتيح {code} زي العربي بالظبط", not missing and not extra,
              f"ناقص {missing[:4]} زيادة {extra[:4]}")
        check(f"{code}: كل القيم نص مش فاضي",
              all(isinstance(v, str) and v.strip() for v in module.STRINGS.values()))
        check(f"{code}: فيه NAME", bool(getattr(module, "NAME", "")))
    check("strings: get_string بترجّع النص",
          strings_pkg.get_string("en", "common.on") == en.STRINGS["common.on"])
    check("strings: مفتاح مش موجود بيرجّع None",
          strings_pkg.get_string("ar", "nope.nope") is None)

    check("العشر لغات موجودين في i18n", set(i18n.codes()) == set(expected))
    check("الافتراضي عربي", i18n.default().code == "ar")
    check("تطبيع الكود",
          i18n.normalise("EN-gb") == "en" and i18n.normalise("FR") == "fr"
          and i18n.normalise("zz") == "ar")
    check("مفتاح ناقص بيرجع للعربي", i18n.for_lang("en")("ctrl.skipped") != "ctrl.skipped")
    check("مفتاح مش موجود خالص بيرجع نفسه", i18n.for_lang("en")("no.such.key") == "no.such.key")
    check("المعاملات بتشتغل", i18n.for_lang("ar")("vote.added", count=1, needed=2).count("1") == 1)
    check("معامل ناقص مابيكسرش", "{title}" in i18n.for_lang("ar")("play.added"))
    check("الاسم بيتعرض", i18n.name("ar") == "العربية" and i18n.name("en") == "English")
    check("اسم كل لغة موجود",
          all(i18n.name(code) and i18n.name(code) != code for code in expected))


# ---------- 7) الكارت ----------


async def test_cards(tmp: pathlib.Path) -> None:
    print("\n— الكارت —")
    cfg = make_config(tmp)
    cards = Thumbnails(cfg.cache_dir)
    check("الصور شغالة (خط موجود)", cards.enabled)

    track_one = Track(title="Amr Diab - Tamally Maak", target="x", source="soundcloud",
                      duration=234, requester_name="حمزة")
    paths = await cards.preview(track_one, tmp / "cards", "ar", 7, 95)
    check("أربع اتجاهات", set(paths) == {"portrait", "cover", "split", "hero"},
          f"طلع {list(paths)}")
    check("كل اتجاه ملف موجود", all(p.exists() and p.stat().st_size > 3000 for p in paths.values()))

    first = await cards.get(track_one, "ar", 7, 95)
    second = await cards.get(track_one, "ar", 7, 95)
    check("الكاش بيرجّع نفس الملف", first == second and first.exists())

    other_time = await cards.get(track_one, "ar", 7, 140)
    check("الوقت جزء من الكاش (شريط التقدّم بيتحرك)", other_time != first)

    english = await cards.get(track_one, "en", 7, 95)
    check("اللغة جزء من الكاش", english != first)

    long_title = Track(title="تراك عربي طويل جداً عشان نشوف اللف والتقطيع في الصورة " * 2,
                       target="x", source="radio", duration=3600, requester_name="Hamza Ahmed")
    for style in ("portrait", "cover", "split", "hero"):
        cards.style = style
        path = await cards.get(long_title, "en", 3, 30)
        check(f"ستايل {style} بيرسم عنوان طويل", path is not None and path.exists())

    # من غير غلاف: لازم يرسم عادي (mono) مش يقف
    no_art = Track(title="Lofi Beat", target="x", source="radio", duration=120,
                   requester_name="Hamza")
    for style in ("portrait", "cover", "split", "hero"):
        cards.style = style
        path = await cards.get(no_art, "ar", 1, 0)
        check(f"من غير غلاف: {style} بيرسم بديل", path is not None and path.exists())

    # الغلاف بيدخل الكارت فعلًا: لينك غلاف مش راضي ينزّل مش بيكسر حاجة
    broken = Track(title="Amr Diab - Tamally Maak", target="x", duration=234,
                   artwork="https://example.invalid/cover.jpg")
    cards.style = "cover"
    path = await cards.get(broken, "ar", 2, 10)
    check("غلاف مش راضي ينزّل: بيرسم من غيره", path is not None and path.exists())
    check("الكاش بيفرّق بين تراك بغلاف وتراك من غيره", path != first)


# ---------- 4.5) حراسة اللينكات ----------


async def test_netguard(tmp: pathlib.Path) -> None:
    print("\n— حراسة اللينكات —")
    from helpers import netguard
    from helpers.thumbs import Thumbnails

    real_resolve, real_head = netguard._resolve_host, netguard._head

    def blocked(url: str, probe: bool = True) -> bool:
        try:
            netguard.check_url_sync(url, probe=probe)
            return False
        except netguard.BlockedTarget:
            return True

    # عناوين مكتوبة على طول، من غير DNS
    for url in ("http://169.254.169.254/latest/meta-data/",
                "http://127.0.0.1:27017/",
                "http://0.0.0.0/",
                "http://10.0.0.5/",
                "http://172.16.3.4/",
                "http://192.168.1.1/",
                "http://100.64.0.1/",
                "http://[::1]/",
                "http://[fe80::1]/",
                "http://[::ffff:127.0.0.1]/"):
        check(f"مرفوض: {url}", blocked(url, probe=False), url)

    for url in ("file:///etc/passwd", "ftp://example.com/x", "gopher://x/", "http://"):
        check(f"مرفوض: {url}", blocked(url, probe=False), url)

    check("عنوان عام بيعدّي",
          netguard.check_url_sync("http://93.184.216.34/x", probe=False).endswith("/x"))

    # أسماء: الفحص على كل العناوين مش أول واحد
    netguard._resolve_host = lambda host, port: ["10.1.2.3"]
    check("اسم بيحل لعنوان داخلي", blocked("http://internal.example/", probe=False))
    netguard._resolve_host = lambda host, port: ["93.184.216.34", "127.0.0.1"]
    check("اسم بيرجّع عنوان عام وواحد داخلي", blocked("http://mixed.example/", probe=False))
    netguard._resolve_host = lambda host, port: ["93.184.216.34"]
    check("اسم عام بيعدّي",
          netguard.check_url_sync("https://soundcloud.com/x/y", probe=False).startswith("https://"))

    # التحويلات: كل خطوة بتتفحص
    netguard._head = lambda url, deadline: "http://169.254.169.254/latest/meta-data/"
    check("تحويل لعنوان داخلي بيترفض", blocked("https://evil.example/go"))

    calls = []
    netguard._head = lambda url, deadline: (calls.append(url), "/next")[1]
    check("تحويل لنفس الهوست مايتلفّش", not blocked("https://loop.example/next"))
    check("ومابيتندهش عليه مرتين", len(calls) == 1, str(len(calls)))

    chain = []
    def hop(url, deadline):
        chain.append(url)
        return f"https://hop{len(chain)}.example/next"
    netguard._head = hop
    check("سلسلة تحويلات طويلة بتترفض", blocked("https://hop0.example/start"))

    calls.clear()
    netguard._head = lambda url, deadline: (calls.append(url), None)[1]
    netguard.check_url_sync("https://plain.example/", probe=False)
    check("probe=False مابيعملش طلب شبكة", calls == [])

    netguard._resolve_host, netguard._head = real_resolve, real_head

    # ومن جوه المسار الحقيقي
    cfg = make_config(tmp)
    try:
        await sources.resolve("http://169.254.169.254/latest/meta-data/", cfg, 900)
        check("resolve بيرفض اللينك الداخلي", False, "عدّى من غير استثناء")
    except sources.SourceError as exc:
        check("resolve بيرفض اللينك الداخلي", exc.key == "src.blocked_link", exc.key)
    check("رسالة الرفض مش بتقول العنوان", "169.254" not in ar("src.blocked_link"))

    # غلاف من لينك داخلي مايتنزّلش
    thumbs = Thumbnails(tmp / "cache")
    art = Track(title="x", target="x", artwork="http://127.0.0.1/cover.jpg")
    check("غلاف من لينك داخلي مايتنزّلش", thumbs._download_artwork(art) is None)


# ---------- 4.6) التكرار والعدّاد ----------


async def test_dedup_and_limits(tmp: pathlib.Path) -> None:
    print("\n— التكرار وحد التنزيل —")
    from core import limits

    queue = ChatQueue()
    first = Track(title="a", target="/tmp/a.m4a", webpage="https://soundcloud.com/x/a")
    queue.add(first)
    check("نفس التراك بيتعرف عليه", queue.position_of(first) == 1)
    check("نفس اللينك بمكان ملف تاني", queue.position_of(
        Track(title="a", target="/tmp/other.m4a", webpage="https://soundcloud.com/x/a")) == 1)
    check("نفس الملف من غير لينك", queue.position_of(
        Track(title="a", target="/tmp/a.m4a")) == 1)
    check("تراك تاني مابيتلخبطش", queue.position_of(
        Track(title="b", target="/tmp/b.m4a", webpage="https://soundcloud.com/x/b")) is None)
    check("تراك من غير ولا لينك", queue.position_of(Track(title="c", target="")) is None)

    # player.enqueue بيرجّع 0 للتكرار ومابيضيفش
    cfg = make_config(tmp)
    store = Storage(None)
    voice, bot = FakeVoice(), FakeBot()
    player = Player(bot, voice, store, Thumbnails(cfg.cache_dir), cfg)  # type: ignore[arg-type]
    track = Track(title="dedup", target="/tmp/real-file.m4a", source="file")
    check("أول إضافة", await player.enqueue(-77, track) == 1)
    check("تاني إضافة بترجّع 0", await player.enqueue(-77, track) == 0)
    check("ومابيتضافش تاني", player.queue(-77).total() == 1, str(player.queue(-77).total()))
    # اتنين /play في نفس اللحظة على طابور فاضي: محدش يتخطى
    chat = -88
    await store.update_settings(chat, max_duration_min=15)
    first = Track(title="race-a", target="/tmp/race-a.m4a", source="file")
    second = Track(title="race-b", target="/tmp/race-b.m4a", source="file")
    places = await asyncio.gather(player.enqueue(chat, first), player.enqueue(chat, second))
    check("التراكين دخلوا الطابور", player.queue(chat).total() == 2,
          str(player.queue(chat).total()))
    check("الأول هو اللي اشتغل", player.queue(chat).current() is first)
    check("والمراكز 1 و2", sorted(places) == [1, 2], str(places))
    check("ومحصلش تشغيل مكرر", voice.played.count((chat, "/tmp/race-a.m4a")) == 1,
          str(voice.played))

    check("رسالة التكرار بتحط اسم التراك في العشر لغات",
          all("X1" in i18n.for_lang(code)("play.already", title="X1") for code in i18n.codes()))

    # العدّاد: مفيش أكتر من الحد شغال في نفس اللحظة
    limits.configure(2)
    running = 0
    top = 0
    async def job():
        nonlocal running, top
        async with limits.download_slot():
            running += 1
            top = max(top, running)
            await asyncio.sleep(0.05)
            running -= 1
    await asyncio.gather(*(job() for _ in range(6)))
    check("الحد بيتمسك", top == 2, f"top={top}")
    check("كله خلص", running == 0)
    check("أعلى رقم اتسجل", limits.peak == 2, str(limits.peak))

    limits.configure(1)
    top = 0
    await asyncio.gather(*(job() for _ in range(3)))
    check("حد 1 يعني واحد واحد", top == 1, f"top={top}")

    # النداء اللي بيرمي استثناء مابيسيبش المكان مقفول
    limits.configure(1)
    async def boom():
        async with limits.download_slot():
            raise RuntimeError("x")
    try:
        await boom()
    except RuntimeError:
        pass
    done = asyncio.Event()
    async def after():
        async with limits.download_slot():
            done.set()
    await asyncio.wait_for(after(), timeout=1)
    check("المكان بيترجع بعد خطأ", done.is_set())

    limits.configure(2)
    check("الحد في الكونفيج", make_config(tmp).max_parallel_downloads == 2)


# ---------- 4.7) كاش التنزيلات ----------


async def test_download_cache(tmp: pathlib.Path) -> None:
    print("\n— كاش التنزيلات —")
    import os
    import time as clock

    from core.cache import DownloadCache, safe_key

    folder = tmp / "cache-dl"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()

    check("مفتاح غريب بيترفض", safe_key("../../etc/passwd") is None)
    check("مفتاح فيه شرطة مائلة بيترفض", safe_key("a/b") is None)
    check("مفتاح عادي بيعدّي", safe_key("dQw4w9WgXcQ") == "dQw4w9WgXcQ")

    cache = DownloadCache(folder, max_bytes=1024 * 1024, ttl_seconds=7 * 86400)
    check("كاش فاضي", cache.lookup("abc") is None)

    song = folder / "abc.webm"
    song.write_bytes(b"x" * 100)
    check("بعد التنزيل بيتلاقى", cache.lookup("abc") == song)
    check("ملف نص التنزيل مايتحسبش", not (folder / "abc.part").exists())

    part = folder / "abc.part"
    part.write_bytes(b"y" * 10)
    check("ملف ناقص مايترجعش", cache.lookup("abc") == song)
    part.unlink()

    # المدة من آخر استخدام
    old = clock.time() - 8 * 86400
    os.utime(song, (old, old))
    check("منتهي المدة مايترجعش", cache.lookup("abc") is None)
    stats = cache.prune()
    check("والتنظيف بيشيله", stats.removed == 1 and not song.exists(), str(stats))
    check("والبايتات اتحسبت", stats.freed == 100, str(stats.freed))

    # السقف: الأقدم استخدامًا بيتشال الأول
    for name, age in (("one", 300), ("two", 200), ("three", 100)):
        path = folder / f"{name}.webm"
        path.write_bytes(b"z" * 10)
        when = clock.time() - age
        os.utime(path, (when, when))
    small = DownloadCache(folder, max_bytes=25, ttl_seconds=7 * 86400)
    check("قبل التنظيف الحجم أكبر من السقف", small.size() == 30, str(small.size()))
    stats = small.prune()
    check("السقف بيتمسك", stats.size <= 25, str(stats.size))
    check("الأقدم هو اللي اتمسح", not (folder / "one.webm").exists())
    check("الأحدث فضل", (folder / "three.webm").exists())
    check("اللي بعده فضل", (folder / "two.webm").exists())
    check("عشان 20 ميجا تحت السقف", stats.kept == 2, str(stats.kept))

    # touch بيرجّع التراك للحياة
    fresh = DownloadCache(folder, max_bytes=1024, ttl_seconds=3600)
    check("الملف لسه موجود", fresh.lookup("two") is not None)
    old = clock.time() - 3600
    os.utime(folder / "two.webm", (old, old))
    strict = DownloadCache(folder, max_bytes=1024, ttl_seconds=60)
    check("بعد ساعة بقى منتهي", strict.lookup("two") is None)
    fresh.touch(folder / "two.webm")
    check("بعد الاستخدام رجع", strict.lookup("two") is not None)

    # ومن جوه المسار الحقيقي: طلب تاني ماينزّلش تاني
    cfg = make_config(tmp)
    configured = sources.configure_cache(cfg.download_dir, 10 * 1024 * 1024, 7)
    check("الكاش اتربط بالمصادر", sources.cache() is configured)
    cfg.download_dir.mkdir(parents=True, exist_ok=True)
    cached_file = cfg.download_dir / "track123.webm"
    cached_file.write_bytes(b"a" * 50)

    info = {"id": "track123", "title": "Cached Song", "duration": 200,
            "webpage_url": "https://soundcloud.com/x/cached-song",
            "thumbnail": "https://i1.sndcdn.com/x.jpg"}
    track = sources._fetch(info, cfg.download_dir)
    check("طلب تاني بياخد الملف من الكاش", track.target == str(cached_file), track.target)
    check("والعنوان من غير تنزيل", track.title == "Cached Song")
    check("والمصدر صح", track.source == "soundcloud")
    check("والغلاف محفوظ", track.artwork.endswith("x.jpg"))
    check("ومفيش ملف تاني اتنزل", len(list(cfg.download_dir.glob("track123*"))) == 1)

    # تراك يوتيوب ملفه اتشال من الكاش: بيتنزّل تاني، مش بيموت
    store = Storage(None)
    player = Player(FakeBot(), FakeVoice(), store, Thumbnails(cfg.cache_dir), cfg)  # type: ignore[arg-type]
    gone = Track(title="gone", target=str(cfg.download_dir / "gone.webm"),
                 source="youtube", webpage="https://www.youtube.com/watch?v=gone")
    real_resolve_url = sources.resolve_url
    sources.resolve_url = lambda url, limit, folder, check=True: Track(
        title="gone", target=str(folder / "gone.webm"), source="youtube", webpage=url)
    fresh_track = await player._refresh_if_needed(
        -55, gone, 900, i18n.for_lang("ar"))
    check("ملف يوتيوب متمسوح بيتنزّل تاني",
          fresh_track is not None and fresh_track.target == gone.target)
    sources.resolve_url = real_resolve_url

    empty = DownloadCache(tmp / "cache-empty", max_bytes=10, ttl_seconds=60)
    check("مجلد مش موجود مايكسرش", empty.entries() == [] and empty.size() == 0)
    sources._cache = None


# ---------- 4.8) إعادة المحاولة والتخطي ----------


async def test_retry_and_fallback(tmp: pathlib.Path) -> None:
    print("\n— إعادة المحاولة والتخطي —")
    import yt_dlp as real_yt_dlp

    check("مهلة = بيحاول تاني", sources._is_transient(RuntimeError("read timed out")))
    check("503 = بيحاول تاني", sources._is_transient(RuntimeError("HTTP Error 503")))
    check("429 = بيحاول تاني", sources._is_transient(RuntimeError("HTTP Error 429")))
    check("كوكيز = مايحاولش", not sources._is_transient(RuntimeError("Sign in to confirm you're not a bot")))
    check("DRM = مايحاولش", not sources._is_transient(RuntimeError("This video is DRM protected")))
    check("404 = مايحاولش", not sources._is_transient(RuntimeError("Video unavailable")))

    cfg = make_config(tmp)
    cfg.download_dir.mkdir(parents=True, exist_ok=True)
    target = cfg.download_dir / "retryme.webm"
    target.write_bytes(b"a" * 20)
    sources._cache = None

    attempts = []
    sleeps = []

    class FlakyYDL:
        def __init__(self, options):
            self.options = options

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def extract_info(self, url, download=True):
            attempts.append(url)
            if len(attempts) < 3:
                raise RuntimeError("HTTP Error 503 from the server")
            return {"id": "retryme", "title": "Retried", "duration": 30,
                    "webpage_url": "https://soundcloud.com/x/retryme"}

        def prepare_filename(self, done):
            return str(target)

    real_sleep = sources.time.sleep
    sources.time.sleep = sleeps.append
    real_ydl = real_yt_dlp.YoutubeDL
    real_yt_dlp.YoutubeDL = FlakyYDL
    info = {"id": "retryme", "title": "Retried", "duration": 30,
            "webpage_url": "https://soundcloud.com/x/retryme"}
    try:
        got = sources._fetch(info, cfg.download_dir)
        check("بعد محاولتين بايظين نجح", got.title == "Retried")
        check("اتحاول 3 مرات", len(attempts) == 3, str(len(attempts)))
        check("استنى بين المحاولات", sleeps == [1.5, 4.0], str(sleeps))
    finally:
        real_yt_dlp.YoutubeDL = real_ydl
        sources.time.sleep = real_sleep

    attempts.clear()
    sleeps.clear()

    class BrokenYDL(FlakyYDL):
        def extract_info(self, url, download=True):
            attempts.append(url)
            raise RuntimeError("Sign in to confirm you're not a bot")

    real_yt_dlp.YoutubeDL = BrokenYDL
    try:
        try:
            sources._fetch(info, cfg.download_dir)
            check("خطأ دائم مايتكررش", False, "عدّى من غير استثناء")
        except RuntimeError:
            check("خطأ دائم مايتكررش", len(attempts) == 1 and sleeps == [],
                  f"{len(attempts)}/{sleeps}")
    finally:
        real_yt_dlp.YoutubeDL = real_ydl

    store = Storage(None)
    bot = FakeBot()

    class PickyVoice(FakeVoice):
        def __init__(self):
            super().__init__()
            self.bad = {"/tmp/broken.m4a"}

        async def play(self, chat_id, target):
            if target in self.bad:
                raise RuntimeError("ffmpeg died")
            await super().play(chat_id, target)

    voice = PickyVoice()
    player = Player(bot, voice, store, Thumbnails(cfg.cache_dir), cfg)  # type: ignore[arg-type]
    chat = -404

    await store.update_settings(chat, max_duration_min=15)
    bad = Track(title="bad", target="/tmp/broken.m4a", source="file")
    good = Track(title="good", target="/tmp/works.m4a", source="file")
    await player.enqueue(chat, bad)
    await player.enqueue(chat, good)
    await asyncio.sleep(0.05)

    played = [target for _, target in voice.played]
    check("التراك البايظ ماشتغلش", "/tmp/broken.m4a" not in played)
    check("اللي بعده اشتغل", "/tmp/works.m4a" in played, str(played))
    check("والعدّاد اتصفّر بعد النجاح", player._failed.get(chat) == 0)

    chat2 = -405
    await store.update_settings(chat2, max_duration_min=15)
    voice.bad.update(f"/tmp/broken{index}.m4a" for index in range(5))
    queue2 = player.queue(chat2)
    for index in range(5):
        queue2.add(Track(title=f"bad{index}", target=f"/tmp/broken{index}.m4a", source="file"))
    await player.start_next(chat2)
    await asyncio.sleep(0.05)
    check("بعد 3 فشل الطابور اتفضّى", player.queue(chat2).total() == 0,
          str(player.queue(chat2).total()))
    check("وفيه رسالة بتقول وقفت",
          any("أكتر من تراك" in item[1] for item in bot.messages), str(bot.messages[-2:]))


# ---------- 4.9) حد الزنّ ----------


async def test_ratelimit() -> None:
    print("\n— حد الزنّ —")
    from core import ratelimit

    clock = [1000.0]
    real_now = ratelimit.now
    ratelimit.now = lambda: clock[0]
    ratelimit.reset()

    allowed = [ratelimit.check(7, -1) for _ in range(ratelimit.USER_LIMIT)]
    check("أول طلبات مسموحة", all(wait == 0 for wait in allowed), str(allowed))
    wait = ratelimit.check(7, -1)
    check("اللي بعدهم بيترفض", wait > 0, str(wait))
    check("والانتظار معقول", 1 <= wait <= ratelimit.USER_WINDOW, str(wait))

    clock[0] += ratelimit.USER_WINDOW + 1
    check("بعد النافذة رجع مسموح", ratelimit.check(7, -1) == 0)

    ratelimit.reset()
    check("مستخدم تاني مالوش علاقة", ratelimit.check(8, -1) == 0)
    check("ومستخدم تالت كمان", ratelimit.check(9, -1) == 0)

    ratelimit.reset()
    for index in range(ratelimit.CHAT_LIMIT):
        ratelimit.check(100 + index, -2)
    chat_wait = ratelimit.check(999, -2)
    check("الجروب نفسه بيتحد", chat_wait > 0, str(chat_wait))
    check("وجروب تاني مش متأثر", ratelimit.check(999, -3) == 0)

    ratelimit.reset()
    ratelimit.users.limit = 2
    ratelimit.users.hit(1)
    ratelimit.users.hit(1)
    check("العدّاد بيعدّ صح", ratelimit.users.count(1) == 2, str(ratelimit.users.count(1)))
    check("والثالث بيترفض", ratelimit.users.hit(1) > 0)
    clock[0] += ratelimit.USER_WINDOW
    check("بعد ما النافذة تعدّي العدّاد بيصفّر", ratelimit.users.count(1) == 0)

    ratelimit.now = real_now
    ratelimit.reset()
    ratelimit.users.limit = ratelimit.USER_LIMIT


# ---------- 5) مصادر ----------


async def test_youtube_cookies(tmp: pathlib.Path) -> None:
    print("\n— كوكيز يوتيوب —")
    cfg = make_config(tmp)
    link = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    # 1) مفيش ملف خالص
    sources.configure_cookies(None)
    check("من غير ملف: الكوكيز مش متاحة", sources.cookies_available() is False)
    check("الافتراضي cookies.txt جنب البوت",
          cfg.yt_cookies.name == "cookies.txt" and cfg.yt_cookies_ready is False,
          str(cfg.yt_cookies))
    try:
        await sources.resolve(link, cfg, 900)
        check("لينك يوتيوب من غير كوكيز بيترفض", False, "عدّى من غير استثناء")
    except sources.SourceError as exc:
        check("لينك يوتيوب من غير كوكيز بيترفض", exc.key == "src.yt_needs_cookies", exc.key)
    try:
        sources.search("amr diab", provider="youtube")
        check("سيرش يوتيوب من غير كوكيز بيترفض", False, "عدّى من غير استثناء")
    except sources.SourceError as exc:
        check("سيرش يوتيوب من غير كوكيز بيترفض", exc.key == "src.yt_needs_cookies", exc.key)

    # 2) ملف مزيّف — yt-dlp بيرفضه، فالمسار التاني لازم يطلع
    fake = tmp / "fake-cookies.txt"
    fake.write_text("this is not a netscape cookies file\n", encoding="utf-8")
    configured = sources.configure_cookies(fake)
    check("ملف موجود: الكوكيز اتقرت", configured == fake and sources.cookies_available())
    check("--cookies بيتبعت لكل نداء yt-dlp",
          sources._options()["cookiefile"] == str(fake), str(sources._options().get("cookiefile")))
    try:
        await sources.resolve(link, cfg, 900)
        check("كوكيز مرفوضة: رسالة واضحة", False, "عدّى من غير استثناء")
    except sources.SourceError as exc:
        check("كوكيز مرفوضة: رسالة واضحة", exc.key == "src.yt_cookies_rejected", exc.key)

    # 3) ملف مش موجود -> configure بيرجّع None ومش بيكسر
    sources.configure_cookies(tmp / "nope.txt")
    check("مسار مش موجود بيتجاهل", sources.cookies_available() is False)
    check("من غير ملف مفيش cookiefile في الخيارات", "cookiefile" not in sources._options())

    # 4) الرسالة نفسها بتقول للمستخدم يعمل إيه
    text = ar("src.yt_needs_cookies")
    check("الرسالة بتذكر cookies.txt", "cookies.txt" in text)
    check("الرسالة بتذكر حساب تاني", "تاني" in text)
    check("الرسالة بالإنجليزي موجودة", "cookies.txt" in i18n.for_lang("en")("src.yt_needs_cookies"))
    sources.configure_cookies(None)


def test_sources() -> None:
    print("\n— المصادر —")
    stations = sources.search_stations("soma")
    check("سيرش الراديو", len(stations) >= 1 and stations[0].uploader == "radio")
    check("الراديو من غير فلتر", len(sources.search_stations("")) == len(sources.STATIONS))
    stream = sources.make_stream_track("https://example.com/live.mp3")
    check("لينك مباشر", stream.source == "radio" and stream.target.endswith(".mp3"))
    artist, title = Track(title="Amr Diab - Tamally Maak", target="x").artist_title
    check("فصل الفنان", (artist, title) == ("Amr Diab", "Tamally Maak"), f"{artist}/{title}")
    check("عنوان من غير شرطة", Track(title="Lofi", target="x").artist_title == ("", "Lofi"))


async def main() -> None:
    tmp = pathlib.Path("/tmp/haydra-tests")
    tmp.mkdir(parents=True, exist_ok=True)

    # الاختبارات دي من غير نت: أي اسم دومين بيرجّع عنوان عام مزيّف،
    # وأي طلب HEAD بيرجّع None (يعني مفيش تحويل).
    from helpers import netguard
    netguard._resolve_host = lambda host, port: ["93.184.216.34"]
    netguard._head = lambda url, deadline: None

    test_queue()
    store = await test_storage(tmp)
    await test_player(tmp, store)
    test_wiring(tmp)
    test_sources()
    await test_netguard(tmp)
    await test_dedup_and_limits(tmp)
    await test_download_cache(tmp)
    await test_retry_and_fallback(tmp)
    await test_ratelimit()
    await test_youtube_cookies(tmp)
    test_i18n()
    await test_cards(tmp)

    print("\n" + ("كل الاختبارات نجحت ✅" if not failures else f"فشل: {failures} ❌"))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
