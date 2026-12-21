"""اختبارات الهاندلرز نفسها، من غير تليجرام.

بنعمل رسالة مزيفة وندوس على الهاندلر المسجل بالاسم، ونتفرج على الرد.

شغّلها: python tests/test_handlers.py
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
from config import Config
from helpers.context import Ctx
from plugins import register_all
from helpers.permissions import Permissions
from core.player import Player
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


class FakeBot:
    def __init__(self) -> None:
        self.messages = []
        self.photos = []

    async def send_message(self, chat_id, text, **kwargs):
        self.messages.append(text)

    async def send_photo(self, chat_id, photo=None, caption=None, **kwargs):
        self.photos.append(caption)

    async def get_chat_member(self, chat_id, user_id):
        status = (
            enums.ChatMemberStatus.ADMINISTRATOR
            if user_id == 1
            else enums.ChatMemberStatus.MEMBER
        )
        return types.SimpleNamespace(status=status)


class ReplyWithDoc:
    """رد على رسالة فيها مستند: download بيكتب الملف في المسار المطلوب."""

    def __init__(self, source: pathlib.Path) -> None:
        self.document = types.SimpleNamespace(file_size=source.stat().st_size,
                                              file_name=source.name)
        self._source = source

    async def download(self, file_name=""):
        target = pathlib.Path(file_name)
        if target.is_dir() or str(file_name).endswith("/"):
            target = target / self._source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self._source.read_bytes())
        return str(target)


class FakeVoice:
    def __init__(self) -> None:
        self.played = []
        self.joined = set()
        self.left = []
        self.participants = 3

    async def play(self, chat_id, target):
        self.played.append(target)
        self.joined.add(chat_id)

    async def leave(self, chat_id):
        self.joined.discard(chat_id)
        self.left.append(chat_id)
        return True

    async def is_connected(self, chat_id):
        return chat_id in self.joined

    async def participant_count(self, chat_id):
        return self.participants

    async def volume(self, chat_id, level):
        self.volume_level = level
        return chat_id in self.joined

    async def mute(self, chat_id):
        return chat_id in self.joined

    async def unmute(self, chat_id):
        return chat_id in self.joined

    @property
    def ping(self):
        return 12

    async def pause(self, chat_id):
        return True

    async def resume(self, chat_id):
        return True

class Reply:
    """اللي بيرجع من reply_text / edit_text."""

    def __init__(self, sink: list) -> None:
        self.sink = sink

    async def edit_text(self, text, reply_markup=None, **kwargs):
        self.sink.append((text, reply_markup))
        return self

    async def reply_text(self, text, reply_markup=None, **kwargs):
        self.sink.append((text, reply_markup))
        return self


class Msg:
    def __init__(self, command: str, user_id: int = 2, chat_id: int = -1001, reply_to=None):
        self.command = command.split()
        self.text = command
        self.chat = types.SimpleNamespace(id=chat_id)
        self.from_user = types.SimpleNamespace(id=user_id, first_name="حمزة")
        self.reply_to_message = reply_to
        self.sent: list = []
        self.id = 1
        self.deleted = False

    async def reply_text(self, text, reply_markup=None, **kwargs):
        self.sent.append((text, reply_markup))
        return Reply(self.sent)

    async def edit_text(self, text, reply_markup=None, **kwargs):
        self.sent.append((text, reply_markup))
        return Reply(self.sent)

    async def delete(self):
        self.deleted = True

    async def download(self, file_name=None):
        return "/tmp/haydra-tests/downloads/fake.mp3"

    async def reply_document(self, document, caption=None, **kwargs):
        self.sent.append((caption or "", None))
        return Reply(self.sent)


class Callback:
    def __init__(self, data: str, user_id: int = 2, chat_id: int = -1001):
        self.data = data
        self.from_user = types.SimpleNamespace(id=user_id, first_name="حمزة")
        self.message = Msg("/x", user_id=user_id, chat_id=chat_id)
        self.answered: list = []

    async def answer(self, text=None, show_alert=False):
        self.answered.append(text)


def make_ctx(tmp: pathlib.Path):
    cfg = Config(api_id=1, api_hash="x", bot_token="1:x", session_string="x", owner_id=999,
                 download_dir=tmp / "downloads", cache_dir=tmp / "cache",
                 max_track_seconds=900, telegram_max_mb=60, mongodb_uri=None)
    client = Client("bot", api_id=1, api_hash="x", bot_token="1:x")
    assistant = Client("assistant", api_id=1, api_hash="x", in_memory=True)
    store = Storage(None)
    bot, voice = FakeBot(), FakeVoice()
    thumbs = Thumbnails(cfg.cache_dir)
    player = Player(bot, voice, store, thumbs, cfg)  # type: ignore[arg-type]
    perms = Permissions(bot, store, cfg.owner_id, cfg.sudo_ids)  # type: ignore[arg-type]

    ctx = Ctx(bot=client, assistant=assistant, config=cfg, store=store, voice=voice,
              player=player, perms=perms, thumbs=thumbs)  # type: ignore[arg-type]
    register_all(ctx)

    handlers = {h.callback.__name__: h.callback
                for group in client.dispatcher.groups.values() for h in group}
    return ctx, handlers, bot, voice, store, client


async def main() -> int:
    tmp = pathlib.Path("/tmp/haydra-handlers")
    tmp.mkdir(parents=True, exist_ok=True)
    ctx, h, bot, voice, store, client = make_ctx(tmp)

    # سيرش مزيّف: من غير نت
    def fake_search(query, limit=5, provider="soundcloud"):
        fake_search.last_provider = provider
        return [Candidate(title=f"{query} 1", url="sc:1"), Candidate(title=f"{query} 2", url="sc:2")]

    def fake_resolve(candidate, limit, download_dir):
        target = pathlib.Path("/tmp/haydra-handlers/downloads/x.m4a")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"fake audio")
        return Track(title=candidate.title, target=str(target),
                     source="soundcloud", duration=180, webpage="sc:1")

    sources.search = fake_search
    sources.resolve_candidate = fake_resolve

    print("\n— /play بالاسم —")
    msg = Msg("/play amr diab", user_id=2)
    await h["play"](client, msg)
    picker = [t for t, _ in msg.sent if t == ar("play.pick")]
    check("طلع اختيارات", bool(picker))
    keyboard = [m for t, m in msg.sent if t == ar("play.pick")][0]
    check("فيه كيبورد بـ 2 أزرار", keyboard is not None and len(keyboard.inline_keyboard) == 2)
    key = keyboard.inline_keyboard[0][0].callback_data.split(":")[1]
    check("الاختيار اتخزن", key in ctx.pending)

    print("\n— اختيار نتيجة —")
    callback = Callback(f"pick:{key}:1", user_id=2)
    await h["pick"](client, callback)
    check("اتشغّل التراك المختار", voice.played and voice.played[-1].endswith("x.m4a"))
    check("الاختيار اتشال بعد الاستخدام", key not in ctx.pending)
    check("رسالة التأكيد", any("✅" in t for t, _ in callback.message.sent))

    print("\n— اختيار قديم —")
    stale = Callback("pick:deadbeef:0")
    await h["pick"](client, stale)
    check("بيقول إنه قديم", ar("play.pick_gone") in stale.answered)

    print("\n— /queue و /np —")
    queue_msg = Msg("/queue", user_id=2)
    await h["show_queue"](client, queue_msg)
    check("الطابور فيه عنوان", any("الطابور" in t for t, _ in queue_msg.sent))

    np_msg = Msg("/np", user_id=2)
    await h["now_playing"](client, np_msg)
    check("كارت الآن", len(bot.photos) + len(bot.messages) >= 1)

    print("\n— الصلاحيات في الأوامر —")
    skip_member = Msg("/skip", user_id=2)
    await h["skip"](client, skip_member)
    check("عضو عادي مايتخطاش", skip_member.sent and skip_member.sent[-1][0] == ar("perm.admins_only"))

    skip_admin = Msg("/skip", user_id=1)
    await h["skip"](client, skip_admin)
    check("المشرف بيتخطى", skip_admin.sent and skip_admin.sent[-1][0] != ar("perm.admins_only"))

    print("\n— التكرار والإعدادات —")
    loop_msg = Msg("/loop one", user_id=1)
    await h["loop"](client, loop_msg)
    check("التكرار اتظبط", ctx.player.queue(-1001).loop == "one")

    bad_loop = Msg("/loop sometimes", user_id=1)
    await h["loop"](client, bad_loop)
    check("تكرار غلط بيترفض", bad_loop.sent[-1][0] == ar("ctrl.loop_usage"))

    setmax = Msg("/setmax 30", user_id=1)
    await h["set_max"](client, setmax)
    settings = await store.get_settings(-1001)
    check("أقصى مدة اتظبطت", settings["max_duration_min"] == 30)

    bad_setmax = Msg("/setmax 999", user_id=1)
    await h["set_max"](client, bad_setmax)
    check("قيمة برة المدى بتترفض", bad_setmax.sent[-1][0] == ar("settings.set_max_usage"))

    setvote = Msg("/setvote 80", user_id=1)
    await h["set_vote"](client, setvote)
    check("نسبة التصويت", (await store.get_settings(-1001))["vote_percent"] == 80)

    vote_off = Msg("/setvote off", user_id=1)
    await h["set_vote"](client, vote_off)
    check("قفل التصويت", (await store.get_settings(-1001))["vote_skip"] is False)

    # يوتيوب من غير cookies.txt: بيترفض برسالة بتقول يعمل إيه
    yt_source = Msg("/setsource youtube", user_id=1)
    await h["set_source"](client, yt_source)
    check("يوتيوب من غير كوكيز بيترفض",
          yt_source.sent[-1][0] == ar("settings.set_source_no_cookies"))
    check("المصدر فضل زي ما هو",
          (await store.get_settings(-1001))["source"] == "soundcloud")

    radio_source = Msg("/setsource radio", user_id=1)
    await h["set_source"](client, radio_source)
    check("الراديو مقبول", (await store.get_settings(-1001))["source"] == "radio")

    print("\n— التصويت —")
    vs = Msg("/voteskip", user_id=2)
    await h["voteskip"](client, vs)
    check("التصويت مقفول", vs.sent[-1][0] == ar("vote.disabled"))

    await store.update_settings(-1001, vote_skip=True)
    await ctx.player.enqueue(-1001, Track(title="v", target=str(tmp / "v.m4a"), source="file"))
    vs2 = Msg("/voteskip", user_id=2)
    await h["voteskip"](client, vs2)
    check("التصويت اتسجل", "🙋" in vs2.sent[-1][0], vs2.sent[-1][0])

    print("\n— البلاي ليست —")
    save = Msg("/saveplaylist روقان", user_id=1)
    await h["save"](client, save)
    check("الحفظ", "روقان" in save.sent[-1][0], save.sent[-1][0])

    listed = Msg("/playlists", user_id=2)
    await h["list_playlists"](client, listed)
    check("القائمة", "روقان" in listed.sent[-1][0])

    load = Msg("/loadplaylist روقان", user_id=1)
    await h["load"](client, load)
    check("التحميل", "روقان" in load.sent[-1][0])

    missing = Msg("/loadplaylist مش_موجودة", user_id=1)
    await h["load"](client, missing)
    check("بلاي ليست مش موجودة", missing.sent[-1][0] == ar("pl.not_found", name="مش_موجودة"))

    delete = Msg("/delplaylist روقان", user_id=1)
    await h["delete"](client, delete)
    check("المسح", delete.sent[-1][0] == ar("pl.deleted", name="روقان"))

    print("\n— اللغة —")
    setlang = Msg("/setlang en", user_id=1)
    await h["set_lang"](client, setlang)
    check("اللغة اتغيرت للإنجليزي", (await store.get_settings(-1001))["language"] == "en")

    settings_en = Msg("/settings", user_id=2)
    await h["show_settings"](client, settings_en)
    check("الإعدادات بقت إنجليزي", "Group settings" in settings_en.sent[-1][0],
          settings_en.sent[-1][0][:40])

    help_en = Msg("/help", user_id=2)
    await h["help_command"](client, help_en)
    check("المساعدة إنجليزي", "Pick a section" in help_en.sent[-1][0],
          help_en.sent[-1][0][:40])

    bad_lang = Msg("/setlang zz", user_id=1)
    await h["set_lang"](client, bad_lang)
    check("لغة مش مدعومة بتترفض", (await store.get_settings(-1001))["language"] == "en")

    back = Msg("/setlang ar", user_id=1)
    await h["set_lang"](client, back)
    check("الرجوع للعربي", (await store.get_settings(-1001))["language"] == "ar")

    print("\n— أوامر صغيرة —")
    volume_ok = Msg("/volume 120", user_id=1)
    await h["volume"](client, volume_ok)
    check("الصوت اتظبط", volume_ok.sent[-1][0] == ar("ctl.volume_set", volume=120))
    check("الصوت وصل للفويس", voice.volume_level == 120)

    volume_bad = Msg("/volume 999", user_id=1)
    await h["volume"](client, volume_bad)
    check("صوت برة المدى بيترفض", volume_bad.sent[-1][0] == ar("ctl.volume_usage"))

    mute_msg = Msg("/mute", user_id=1)
    await h["mute"](client, mute_msg)
    check("الكتم", mute_msg.sent[-1][0] == ar("ctl.muted"))

    unmute_msg = Msg("/unmute", user_id=1)
    await h["unmute"](client, unmute_msg)
    check("فك الكتم", unmute_msg.sent[-1][0] == ar("ctl.unmuted"))

    ping_msg = Msg("/ping", user_id=2)
    await h["ping"](client, ping_msg)
    check("بينج بيرد بالزمن", "12" in ping_msg.sent[-1][0])

    active_msg = Msg("/active", user_id=1)
    await h["active"](client, active_msg)
    check("active بيعرض الشاتات", ar("active.header", count=1) in active_msg.sent[-1][0])

    active_denied = Msg("/active", user_id=2)
    await h["active"](client, active_denied)
    check("active للمشرفين بس", active_denied.sent[-1][0] == ar("perm.admins_only"))

    print("\n— كوكيز يوتيوب —")
    # ملف مزيّف: لازم يترفض من غير ما يتكتب مكان الملف الحقيقي
    bad = pathlib.Path("/tmp/haydra-handlers/bad-cookies.txt")
    bad.write_text("hello\nworld\n", encoding="utf-8")
    bad_msg = Msg("/cookies", user_id=999)
    bad_msg.reply_to_message = ReplyWithDoc(bad)
    await h["cookies"](client, bad_msg)
    check("ملف مش كوكيز بيترفض", bad_msg.sent[-1][0] == ar("cookies.bad"))
    check("مفيش ملف اتكتب", not ctx.config.yt_cookies.exists())

    good = pathlib.Path("/tmp/haydra-handlers/good-cookies.txt")
    good.write_text(
        "# Netscape HTTP Cookie File\n"
        ".youtube.com\tTRUE\t/\tTRUE\t1999999999\tSID\tabc\n"
        ".youtube.com\tTRUE\t/\tTRUE\t1999999999\tHSID\tdef\n"
        ".example.com\tTRUE\t/\tFALSE\t1999999999\tx\ty\n",
        encoding="utf-8",
    )
    good_msg = Msg("/cookies", user_id=999)
    good_msg.reply_to_message = ReplyWithDoc(good)
    await h["cookies"](client, good_msg)
    check("الكوكيز اتخزنت", ctx.config.yt_cookies.is_file())
    check("الرد فيه العدد", "3" in good_msg.sent[-1][0] and "2" in good_msg.sent[-1][0],
          good_msg.sent[-1][0])
    check("صلاحية الملف 600", oct(ctx.config.yt_cookies.stat().st_mode)[-3:] == "600",
          oct(ctx.config.yt_cookies.stat().st_mode)[-3:])
    check("sources بقى شايف الكوكيز", sources.cookies_available())

    status_msg = Msg("/cookies", user_id=999)
    await h["cookies"](client, status_msg)
    check("الحالة بتقول موجود", ar("cookies.state_found") in status_msg.sent[-1][0])

    stranger = Msg("/cookies", user_id=2)
    await h["cookies"](client, stranger)
    check("الكوكيز للسودو بس", stranger.sent[-1][0] == ar("perm.sudo_only"))
    ctx.config.yt_cookies.unlink(missing_ok=True)
    sources.configure_cookies(None)

    print("\n— الحظر —")
    bl = Msg("/blacklist -1009", user_id=999)
    await h["blacklist"](client, bl)
    check("الشات اتحظر", await store.is_blacklisted(-1009))
    check("الرد بيقول اتحظر", bl.sent[-1][0] == ar("black.added"))

    blocked = Msg("/ping", user_id=2, chat_id=-1009)
    await h["ping"](client, blocked)
    check("البوت بيرفض في شات محظور", blocked.sent[-1][0] == ar("black.refused"))

    listed = Msg("/blacklisted", user_id=999)
    await h["list_blacklisted"](client, listed)
    check("القايمة فيها الشات", "-1009" in listed.sent[-1][0])

    wl = Msg("/whitelist -1009", user_id=999)
    await h["whitelist"](client, wl)
    check("الحظر اتفك", not await store.is_blacklisted(-1009))

    ok = Msg("/ping", user_id=2, chat_id=-1009)
    await h["ping"](client, ok)
    check("بيرد تاني بعد فك الحظر", ok.sent[-1][0] != ar("black.refused"))

    denied_bl = Msg("/blacklist -1008", user_id=2)
    await h["blacklist"](client, denied_bl)
    check("غير السودو مايحظرش", denied_bl.sent[-1][0] == ar("perm.sudo_only"))

    print("\n— التصريح —")
    auth_msg = Msg("/auth 555", user_id=1)
    await h["auth"](client, auth_msg)
    check("اتضاف للقايمة", "555" in auth_msg.sent[-1][0] or ar("auth.added", name="555") in auth_msg.sent[-1][0])
    check("متخزن", 555 in await store.list_auth(-1001))

    # واحد متصرح له يتحكم من غير ما يبقى أدمن
    voice.participants = 3
    await ctx.player.enqueue(-1001, Track(title="auth track", target="/tmp/a.m4a", duration=10))
    pause_msg = Msg("/pause", user_id=555)
    await h["pause"](client, pause_msg)
    check("المتصرح له يقدر يتحكم", pause_msg.sent[-1][0] != ar("perm.admins_only"),
          pause_msg.sent[-1][0])
    await ctx.player.resume(-1001)
    await ctx.player.stop(-1001)

    unauth_msg = Msg("/unauth 555", user_id=1)
    await h["unauth"](client, unauth_msg)
    check("اتشال من القايمة", 555 not in await store.list_auth(-1001))

    denied = Msg("/auth 777", user_id=2)
    await h["auth"](client, denied)
    check("غير المشرف مايصرحش", denied.sent[-1][0] == ar("perm.admins_only"))

    print("\n— /song —")
    song_ok = Msg("/song amr diab", user_id=2)
    await h["song"](client, song_ok)
    check("المستند اتبعت", any("amr diab" in (c or "") for c, _ in song_ok.sent),
          str(song_ok.sent[-1:]))

    song_empty = Msg("/song", user_id=2)
    await h["song"](client, song_empty)
    check("من غير اسم بيقول الاستخدام", song_empty.sent[-1][0] == ar("song.usage"))

    print("\n— الخروج التلقائي —")
    await ctx.store.update_settings(-1001, autoleave=True)
    await ctx.player.enqueue(-1001, Track(title="idle one", target="/tmp/x.m4a",
                                          duration=10, requester_name="Hamza"))
    voice.participants = 3
    check("فيه ناس في الكول: مابيخرجش",
          await ctx.player.autoleave_tick() == []
          and ctx.player.queue(-1001).current() is not None)

    voice.participants = 1
    left = await ctx.player.autoleave_tick()
    check("كول فاضي: بيخرج", -1001 in left, str(left))
    check("ومابيفضلش شغّال", ctx.player.queue(-1001).current() is None)

    await ctx.store.update_settings(-1001, autoleave=False)
    await ctx.player.enqueue(-1001, Track(title="idle two", target="/tmp/y.m4a",
                                          duration=10, requester_name="Hamza"))
    voice.participants = 1
    check("مقفول: مابيخرجش", await ctx.player.autoleave_tick() == [])
    await ctx.player.stop(-1001)
    await ctx.store.update_settings(-1001, autoleave=True)
    voice.participants = 3

    print("\n— المسح التلقائي —")
    await ctx.store.update_settings(-1001, cleanmode=False)
    off = Msg("/ping")
    await h["ping"](client, off)
    await asyncio.sleep(0.05)
    check("مقفول: الأمر بيفضل", off.deleted is False)

    await ctx.store.update_settings(-1001, cleanmode=True, clean_delay=0)
    on = Msg("/ping")
    await h["ping"](client, on)
    await asyncio.sleep(0.05)
    check("مفعّل: الأمر بيتمسح", on.deleted is True)

    card = Callback("set:cleanmode", user_id=1)
    await h["settings_button"](client, card)
    await asyncio.sleep(0.05)
    check("الزرار مايتلغي تلقائي", card.message.deleted is False)
    check("الزرار بيقلّب الإعداد",
          (await ctx.store.get_settings(-1001))["cleanmode"] is False)

    await ctx.store.update_settings(-1001, cleanmode=False, clean_delay=30)

    print("\n— السودو —")
    add = Msg("/addsudo 12345", user_id=999)
    await h["add_sudo"](client, add)
    check("إضافة سودو", 12345 in await store.list_sudo())

    not_owner = Msg("/addsudo 555", user_id=2)
    await h["add_sudo"](client, not_owner)
    check("غير المالك مايضيفش", not_owner.sent[-1][0] == ar("perm.owner_only"))

    stats = Msg("/stats", user_id=999)
    await h["stats"](client, stats)
    check("الإحصائيات", "📊" in stats.sent[-1][0])

    print("\n— الخاص —")
    private = Msg("/play test", user_id=2, chat_id=5)
    await h["play_private"](client, private)
    check("الخاص بيترفض", private.sent[-1][0] == ar("play.private_only"))

    print("\n" + ("كل اختبارات الهاندلرز نجحت ✅" if not failures else f"فشل: {failures} ❌"))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
