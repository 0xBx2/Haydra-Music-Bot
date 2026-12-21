"""كل الكلام اللي البوت بيقوله، في مكان واحد.

لو عايز تغيّر أي رسالة، غيّرها هنا ومش هتلمس باقي الكود. كل الرسايل
بالمصري عشان اللي بيستخدم البوت يقراها من غير ترجمة.
"""

from __future__ import annotations

# ---------- عام ----------

START = (
    "أهلاً 👋\n"
    "أنا بوت ميوزك بشغّل أغاني في الفويس شات.\n\n"
    "ضيفني في جروب، خليني أدمن، افتح فويس شات، وبعدها:\n\n"
    "{usage}"
)

USAGE = (
    "▶️ /play اسم الأغنية أو لينك\n"
    "⏭ /skip — تخطي (للمشرفين)\n"
    "🙋 /voteskip — تصويت على التخطي\n"
    "⏸ /pause — إيقاف مؤقت (للمشرفين)\n"
    "▶️ /resume — تكملة\n"
    "⏹ /stop — وقف وخروج\n"
    "🔁 /loop off|one|all — التكرار\n"
    "🔀 /shuffle — خلط الطابور\n"
    "🧹 /clear — فضّي الطابور\n"
    "📜 /queue — الطابور\n"
    "🎵 /np — اللي بيتشغّل دلوقتي\n"
    "📻 /radio — محطات راديو\n"
    "💾 /saveplaylist اسم · /playlists · /loadplaylist · /delplaylist\n"
    "⚙️ /settings — إعدادات الشات"
)

PRIVATE_ONLY_GROUP = "أنا بشتغل في الجروبات بس. ضيفني في جروب الأول."

UNKNOWN_ERROR = "حصلت مشكلة: {error}"

# ---------- البحث والاختيار ----------

SEARCHING = "بدوّر…"
NO_RESULTS = "مفيش نتايج لـ «{query}»."
PICK_ONE = "اختار واحدة:"
PICK_GONE = "الاختيار ده قديم، ابعت /play تاني."
PICK_TAKEN = "حد اختار الأغنية دي خلاص."

YT_REFUSED = (
    "يوتيوب رافض IP السيرفر، فاللينك ده مش هيشتغل.\n"
    "استخدم لينك ساوند كلاود، أو لينك صوت مباشر، أو اسم أغنية."
)

TOO_LONG = "التراك ده {length} دقيقة، أكبر من الحد ({limit} دقيقة). اختار أغنية، مش ميكس."
NOT_PLAYABLE = "مش قادر أشغّل ده: {reason}"

EMPTY_QUERY = "اكتب /play وبعدها اسم الأغنية أو لينك."

# ---------- الملفات ----------

FILE_TOO_BIG = "الملف {size} ميجا، والحد {limit} ميجا."
FILE_DOWNLOADING = "بنزّل الملف…"
FILE_READY = "الملف اتحمّل: {title}"

# ---------- الطابور ----------

ADDED_TO_QUEUE = "اتضافت في الطابور: {title}\nمكانها #{position}"
QUEUE_EMPTY = "الطابور فاضي."
QUEUE_HEADER = "📜 الطابور ({count} تراك) — التكرار: {loop}"
QUEUE_NOW = "▶️ {title}"
QUEUE_NEXT = "{index}. {title} — {duration}"
QUEUE_MORE = "…و {count} كمان"

NOW_PLAYING = "🎵 بيتشغّل دلوقتي\n{title}\n{details}"
NOW_PLAYING_DETAILS = "👤 {requester} · ⏱ {duration} · 🔁 {loop}"
NOW_NOTHING = "مفيش حاجة بتتشغّل."

SKIPPED = "⏭ اتخطّت."
QUEUE_ENDED = "خلص الطابور، خرجت من الفويس."
PAUSED = "⏸ وقفت مؤقتاً."
RESUMED = "▶️ كملت."
STOPPED = "⏹ وقفت وخرجت من الفويس."
NOT_IN_CALL = "أنا مش في فويس شات هنا."
NO_ACTIVE_CALL = "مفيش فويس شات شغال في الجروب. افتح واحد الأول."
NOTHING_PLAYING = "مفيش حاجة بتتشغّل."

LOOP_SET = "🔁 التكرار: {mode}"
LOOP_USAGE = "استخدم: /loop off أو /loop one أو /loop all"
LOOP_NAMES = {"off": "مقفول", "one": "التراك ده", "all": "الطابور كله"}

SHUFFLED = "🔀 خلطت الطابور."
CLEARED = "🧹 فضيت الطابور ({count} تراك)."

# ---------- التصويت ----------

VOTE_DISABLED = "التصويت مقفول في الشات ده."
VOTE_ADDED = "🙋 صوتك اتسجل ({count}/{needed})."
VOTE_ALREADY = "انت صوتت خلاص."
VOTE_PASSED = "✅ التصويت نجح، بنتخطى."
VOTE_NOT_ENOUGH = "محتاجين {needed} صوت، فيه {count} دلوقتي."

# ---------- الإعدادات ----------

SETTINGS_CARD = (
    "⚙️ إعدادات الشات\n"
    "⏱ أقصى مدة: {max_duration} دقيقة\n"
    "🗳 التصويت: {vote}\n"
    "📊 نسبة التصويت: {percent}%\n"
    "🎧 المصدر الافتراضي: {source}\n"
    "▶️ شغّلنا: {plays} تراك"
)
ON = "مفتوح"
OFF = "مقفول"

SET_MAX_USAGE = "استخدم: /setmax 20 (بالدقايق، من 1 لـ 180)"
SET_VOTE_USAGE = "استخدم: /setvote 60 (نسبة من 10 لـ 100)"
SET_SOURCE_USAGE = "استخدم: /setsource soundcloud أو /setsource radio"
SETTING_SAVED = "✅ اتحفظ: {name} = {value}"

SOURCE_NAMES = {"soundcloud": "ساوند كلاود", "radio": "راديو"}

# ---------- البلاي ليست ----------

PLAYLIST_SAVED = "💾 اتحفظت «{name}» وفيها {count} تراك."
PLAYLIST_EMPTY = "الطابور فاضي، مفيش حاجة تتحفظ."
PLAYLIST_NOT_FOUND = "مفيش بلاي ليست اسمها «{name}»."
PLAYLIST_LOADED = "📥 اتحمّلت «{name}» وفيها {count} تراك."
PLAYLIST_DELETED = "🗑 اتمسحت «{name}»."
PLAYLIST_LIST = "💾 البلاي ليستات ({count}):\n{lines}"
PLAYLIST_NONE = "مفيش بلاي ليستات محفوظة في الشات ده."
PLAYLIST_USAGE = "استخدم: /saveplaylist اسم"

# ---------- الصلاحيات ----------

ADMINS_ONLY = "الأمر ده للمشرفين بس."
OWNER_ONLY = "الأمر ده لمالك البوت بس."
SUDO_ONLY = "الأمر ده للسودو بس."

SUDO_ADDED = "✅ {name} بقى سودو."
SUDO_REMOVED = "🗑 {name} مش سودو خلاص."
SUDO_MISSING = "مفيش سودو بالرقم ده."
SUDO_LIST = "👑 السودو ({count}):\n{lines}"
SUDO_USAGE = "استخدم: /addsudo بالرد على رسالة الشخص، أو /addsudo 123456789"

STATS = (
    "📊 إحصائيات\n"
    "⏱ شغال من: {uptime}\n"
    "💬 جروبات: {chats}\n"
    "🎵 بيتشغّل دلوقتي: {playing}\n"
    "🗄 قاعدة البيانات: {database}\n"
    "🧠 الذاكرة: {memory}"
)

# ---------- الراديو ----------

RADIO_HEADER = "📻 محطات الراديو — دوس على واحدة:"

# ---------- الأزرار ----------

BTN_PICK = "{index}. {title}"
BTN_QUEUE = "📜 الطابور"
BTN_STOP = "⏹ وقف"
BTN_SKIP = "⏭ تخطي"
