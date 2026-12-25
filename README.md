# بوت ميوزك تليجرام — حَيدرة

بوت يشغّل الصوت في الفويس شات بتليجرام عبر حساب مساعد، مع طابور وإعدادات لكل جروب.

**قيد التطوير** — راجع قسم «قيد التطوير» قبل الاستخدام.

---

# العربية

## نظرة عامة

- **Python 3.10+**، `kurigram` (Pyrogram) للبوت، `py-tgcalls` للفويس شات.
- **yt-dlp** للتنزيل، **ffmpeg** لتحويل الصوت، **Pillow** لكارت «بيتشغّل الآن».
- **MongoDB اختياري** (`motor`) للإعدادات والبلاي ليستات؛ بدونه كل شيء في الذاكرة.
- عشر لغات في `strings/`، الافتراضي العربية، وكل جروب يختار لغته.

## المميزات

- مصادر: ساوند كلاود (الافتراضي)، يوتيوب (بكوكيز)، رابط صوت مباشر، محطات راديو، ملفات مرفوعة في تليجرام، وملفات على السيرفر.
- طابور لكل جروب مع قفل يمنع تشغيل تراكين في نفس اللحظة.
- تصويت تخطي، تكرار، خلط، صوت، كتم المساعد.
- إعدادات لكل جروب: أقصى مدة، نسبة التصويت، المصدر الافتراضي، اللغة، الخروج التلقائي.
- بلاي ليستات لكل جروب.
- كارت «بيتشغّل الآن» بأربعة أنماط (`CARD_STYLE`)، بغلاف الأغنية وشريط تقدّم.
- كاش تنزيلات بحد حجم ومدة صلاحية.
- صلاحيات: مالك، سودو، مشرف الجروب.

## الأوامر

| الأمر | الوظيفة | من يستخدمه |
| --- | --- | --- |
| `/play <اسم أو رابط>` | بحث واختيار من 5 نتائج، أو تشغيل رابط مباشرة | الكل |
| `/play` بالرد على ملف صوتي | تشغيل الملف نفسه | الكل |
| `/queue` · `/np` | الطابور · كارت التراك الحالي | الكل |
| `/voteskip` | تصويت على التخطي | الكل |
| `/radio` · `/song <اسم>` | محطات جاهزة · تنزيل ملف | الكل |
| `/skip` · `/pause` · `/resume` · `/stop` · `/leave` | التحكم في التشغيل | مشرف/سودو |
| `/loop off\|one\|all` · `/shuffle` · `/clear` | التكرار والطابور | مشرف/سودو |
| `/settings` | إعدادات الجروب بالأزرار | الكل |
| `/setmax` · `/setvote` · `/setsource` · `/setlang` | إعدادات الجروب | مشرف/سودو |
| `/volume 1-200` · `/mute` · `/unmute` | الصوت | مشرف/سودو |
| `/ping` · `/active` · `/reload` | أدوات | الكل/سودو |
| `/cookies` | رفع `cookies.txt` أو عرض حالته | سودو |
| `/saveplaylist` · `/playlists` · `/loadplaylist` · `/delplaylist` | بلاي ليستات | الكل/مشرف |
| `/auth` · `/unauth` | تصريح شخص بالتحكم | مشرف/سودو |
| `/blacklist` · `/whitelist` · `/blacklisted` | حظر/سماح شات | سودو |
| `/addsudo` · `/delsudo` · `/sudoers` · `/stats` | إدارة السودو والإحصائيات | المالك/سودو |

## التشغيل

```bash
sudo apt install -y ffmpeg python3-venv fonts-dejavu-core
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # املأ API_ID و API_HASH و BOT_TOKEN و OWNER_ID
python make_session.py        # على جهازك، ثم ضع SESSION_STRING في .env
python bot.py
```

- في @BotFather: `/setprivacy` ← **Disable**، وإلا البوت لا يرى رسائل الجروب.
- أضف البوت والحساب المساعد إلى الجروب، واجعل البوت مشرفًا، وافتح فويس شات.
- على Pterodactyl: الخطوات في [DEPLOY.md](DEPLOY.md).

### الاختبارات

```bash
python tests/test_offline.py    # طبقات المصادر والتخزين والكاش والكارت
python tests/test_handlers.py   # الهاندلرز برسائل مزيّفة، بدون تليجرام
```

## متغيرات البيئة

| المتغير | الوظيفة |
| --- | --- |
| `API_ID`, `API_HASH` | بيانات تطبيق تليجرام من my.telegram.org |
| `BOT_TOKEN` | توكن البوت من @BotFather |
| `SESSION_STRING` | جلسة الحساب المساعد من `make_session.py` |
| `OWNER_ID`, `SUDO_USERS` | المالك ومستخدمو السودو |
| `MONGODB_URI` | اختياري؛ بدونه التخزين في الذاكرة |
| `DOWNLOAD_DIR`, `CACHE_DIR` | مجلدا التنزيل والكاش |
| `MAX_TRACK_MINUTES`, `TELEGRAM_MAX_MB` | حدود المدة والحجم |
| `MAX_PARALLEL_DOWNLOADS` | عدد التنزيلات المتزامنة |
| `DOWNLOAD_CACHE_MB`, `DOWNLOAD_TTL_DAYS` | حد الكاش ومدة صلاحيته |
| `YT_COOKIES` | مسار ملف كوكيز يوتيوب |
| `CARD_STYLE` | `portrait` \| `cover` \| `split` \| `hero` |
| `AVATAR_PATH`, `THUMB_FONT` | صورة الكارت وخطّه |

## بنية المشروع

```
config.py            قراءة .env
bot.py               التوصيل والتشغيل
make_session.py      إنشاء جلسة الحساب المساعد
core/                المحرّك: calls, player, playqueue, sources, storage, cache
helpers/             context, i18n, thumbs, permissions, decorators, filters
plugins/             الأوامر، ملف لكل مجموعة
strings/             نصوص عشر لغات
tests/               اختبارات offline وhandlers
assets/              صورة الكارت
```

## قيد التطوير

- **`/lyrics` و`/search` مذكوران في نص المساعدة ولا يوجد لهما تنفيذ** في `plugins/`.
- **`/seek` غير مدعوم** في نسخة `py-tgcalls` المستخدمة، والرسالة تقول ذلك صريحًا.
- **بدون `MONGODB_URI`** كل الإعدادات والبلاي ليستات والسودو في الذاكرة وتضيع مع إعادة التشغيل.
- **يوتيوب يعتمد على كوكيز حساب** تنتهي كل أسابيع، ويتطلب تصديرها من جديد.
- **لا CI**: الاختبارات محلية فقط، ولا يوجد اختبار لتشغيل فويس حقيقي.
- **إدارة التنزيلات آلية فقط** (حد حجم وTTL)؛ لا يوجد أمر لمسحها يدويًا.
- **قائمة محطات الراديو ثابتة** في `core/sources.py`، ولا توجد قوائم إقليمية.

## حدود معروفة

- الذاكرة: البوت ~100 ميجا، و ffmpeg ~21 ميجا لكل تراك، و yt-dlp ~42 ميجا أثناء التنزيل.
- الحساب المساعد معرّض للحظر عند الاستخدام العدواني؛ استخدم حسابًا منفصلًا.
- البوت يشغّل أغاني كاملة؛ مسؤولية الاستخدام والحقوق على المشغّل.

## الرخصة

GPL-3.0 — انظر [`LICENSE`](LICENSE). Copyright (C) 2026 0xBx2.

---

# English

## Overview

- **Python 3.10+**, `kurigram` (Pyrogram) for the bot, `py-tgcalls` for voice chat.
- **yt-dlp** for downloads, **ffmpeg** for audio conversion, **Pillow** for the now-playing card.
- **MongoDB optional** (`motor`) for settings and playlists; without it everything lives in memory.
- Ten languages under `strings/`, Arabic by default, selected per group.

## Features

- Sources: SoundCloud (default), YouTube (cookies), direct audio links, radio stations, Telegram uploads, and files on the server.
- Per-group queue with a lock that prevents two tracks playing at once.
- Vote skip, loop, shuffle, volume, assistant mute.
- Per-group settings: max duration, vote ratio, default source, language, auto-leave.
- Per-group playlists.
- Now-playing card in four styles (`CARD_STYLE`), with artwork and a real progress bar.
- Download cache with a size cap and TTL.
- Roles: owner, sudo, group admin.

## Commands

| Command | Purpose | Who |
| --- | --- | --- |
| `/play <name or link>` | Search and pick from 5 results, or play a link directly | everyone |
| `/play` as a reply to an audio file | Play that file | everyone |
| `/queue` · `/np` | Queue · now-playing card | everyone |
| `/voteskip` | Vote to skip | everyone |
| `/radio` · `/song <name>` | Preset stations · download a file | everyone |
| `/skip` · `/pause` · `/resume` · `/stop` · `/leave` | Playback control | admin/sudo |
| `/loop off\|one\|all` · `/shuffle` · `/clear` | Loop and queue | admin/sudo |
| `/settings` | Group settings via buttons | everyone |
| `/setmax` · `/setvote` · `/setsource` · `/setlang` | Group settings | admin/sudo |
| `/volume 1-200` · `/mute` · `/unmute` | Volume | admin/sudo |
| `/ping` · `/active` · `/reload` | Utilities | everyone/sudo |
| `/cookies` | Upload `cookies.txt` or show its state | sudo |
| `/saveplaylist` · `/playlists` · `/loadplaylist` · `/delplaylist` | Playlists | everyone/admin |
| `/auth` · `/unauth` | Grant a user control rights | admin/sudo |
| `/blacklist` · `/whitelist` · `/blacklisted` | Block or allow a chat | sudo |
| `/addsudo` · `/delsudo` · `/sudoers` · `/stats` | Sudo management and stats | owner/sudo |

## Run

```bash
sudo apt install -y ffmpeg python3-venv fonts-dejavu-core
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # fill API_ID, API_HASH, BOT_TOKEN, OWNER_ID
python make_session.py        # on your machine, then put SESSION_STRING in .env
python bot.py
```

- In @BotFather: `/setprivacy` → **Disable**, otherwise the bot cannot see group messages.
- Add the bot and the assistant account to the group, make the bot an admin, start a voice chat.
- On Pterodactyl: see [DEPLOY.md](DEPLOY.md).

### Tests

```bash
python tests/test_offline.py    # sources, storage, cache and card layers
python tests/test_handlers.py   # handlers with fake messages, no Telegram
```

## Environment

| Variable | Purpose |
| --- | --- |
| `API_ID`, `API_HASH` | Telegram app credentials from my.telegram.org |
| `BOT_TOKEN` | Bot token from @BotFather |
| `SESSION_STRING` | Assistant account session from `make_session.py` |
| `OWNER_ID`, `SUDO_USERS` | Owner and sudo users |
| `MONGODB_URI` | Optional; in-memory storage without it |
| `DOWNLOAD_DIR`, `CACHE_DIR` | Download and cache directories |
| `MAX_TRACK_MINUTES`, `TELEGRAM_MAX_MB` | Duration and size limits |
| `MAX_PARALLEL_DOWNLOADS` | Concurrent downloads |
| `DOWNLOAD_CACHE_MB`, `DOWNLOAD_TTL_DAYS` | Cache size cap and TTL |
| `YT_COOKIES` | Path to the YouTube cookies file |
| `CARD_STYLE` | `portrait` \| `cover` \| `split` \| `hero` |
| `AVATAR_PATH`, `THUMB_FONT` | Card avatar and font |

## Layout

```
config.py            .env loading
bot.py               wiring and startup
make_session.py      assistant session generator
core/                engine: calls, player, playqueue, sources, storage, cache
helpers/             context, i18n, thumbs, permissions, decorators, filters
plugins/             commands, one module per group
strings/             ten languages
tests/               offline and handler tests
assets/              card avatar
```

## Status

**Under active development.**

- **`/lyrics` and `/search` are listed in the help text but have no implementation** in `plugins/`.
- **`/seek` is unsupported** by the pinned `py-tgcalls` version; the bot says so explicitly.
- **Without `MONGODB_URI`** settings, playlists and sudo list live in memory and are lost on restart.
- **YouTube depends on account cookies** that expire every few weeks and must be re-exported.
- **No CI**: tests are local only, and nothing exercises a real voice chat.
- **Download cleanup is automatic only** (size cap and TTL); there is no manual purge command.
- **The radio station list is hardcoded** in `core/sources.py`; no regional lists.

## Known limits

- Memory: bot ~100 MB, ffmpeg ~21 MB per track, yt-dlp ~42 MB during a download.
- The assistant account risks a ban under aggressive use; use a separate account.
- The bot plays full tracks; usage and rights are the operator's responsibility.

## License

GPL-3.0 — see [`LICENSE`](LICENSE). Copyright (C) 2026 0xBx2.
