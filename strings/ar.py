"""كل كلام البوت — مصري.

الملف ده قاموس واحد: مفتاح -> نص. أي ملف تاني في البوت بيطلب المفتاح ده
عن طريق i18n، ومابيكتبش نص بنفسه. عشان كده:

  * تغيير أي رسالة = تعديل سطر واحد هنا
  * إضافة لغة = ملف زي ده في strings/ وسطر في i18n.AVAILABLE

المفاتيح مقسّمة بالعربي: commands, playback, sources, queue, control,
nowplaying, votes, settings, playlists, permissions, admin, radio, cards,
errors.

أي مفتاح ناقص هنا بيرجع للعربي (لو اللغة التانية) أو للمفتاح نفسه، فمفيش
كراش لو نسيت واحد.
"""

from __future__ import annotations

LANG = "ar"
NAME = "العربية"

STRINGS: dict[str, str] = {
    # ======================================================================
    # عام
    # ======================================================================
    "common.on": "مفتوح",
    "common.off": "مقفول",
    "common.unknown_user": "حد",
    "common.unknown_duration": "؟",
    "common.untitled": "بدون اسم",
    "common.minutes": "{value} دقيقة",
    "common.list_item": "• {text}",
    "common.bullet_line": "• {name} ({uid})",
    "common.yes": "أيوه",
    "common.no": "لأ",

    # ======================================================================
    # الأوامر والمساعدة
    # ======================================================================
    "cmd.start": (
        "أهلاً 👋\n"
        "أنا بوت ميوزك بشغّل أغاني في الفويس شات.\n\n"
        "ضيفني في جروب، خليني أدمن، افتح فويس شات، وبعدها:\n\n"
        "{usage}"
    ),
    "cmd.usage": (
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
    ),
    "cmd.id": "chat_id: `{chat}`\nuser_id: `{user}`",

    # ======================================================================
    # التشغيل والبحث
    # ======================================================================
    "play.empty_query": "اكتب /play وبعدها اسم الأغنية أو لينك.",
    "play.searching": "بدوّر…",
    "play.no_results": "مفيش نتايج لـ «{query}».",
    "play.pick": "اختار واحدة:",
    "play.pick_gone": "الاختيار ده قديم، ابعت /play تاني.",
    "play.added": "اتضافت في الطابور: {title}\nمكانها #{position}",
    "play.private_only": "أنا بشتغل في الجروبات بس. ضيفني في جروب الأول.",
    "play.telegram_title": "ملف تليجرام",
    "play.file_downloading": "بنزّل الملف…",
    "play.file_ready": "الملف اتحمّل: {title}",
    "play.file_too_big": "الملف {size} ميجا، والحد {limit} ميجا.",
    "play.choosing": "⏳ {title}",
    "play.chosen": "✅ {title}",

    # ======================================================================
    # المصادر والأخطاء اللي بتيجي منها
    # ======================================================================
    "src.yt_needs_cookies": (
        "يوتيوب محتاج كوكيز على السيرفر ده.\n"
        "حط ملف cookies.txt جنب البوت (نفس فولدر bot.py): صدّره من إضافة "
        "«Get cookies.txt LOCALLY» في المتصفح، من حساب جوجل تاني مش حسابك الأساسي.\n"
        "من غير الملف ده يوتيوب هيفضل يرفض."
    ),
    "src.yt_cookies_rejected": (
        "يوتيوب رفض الكوكيز اللي في cookies.txt (خلصت أو الحساب اتحظر).\n"
        "صدّر الملف تاني من المتصفح بنفس الحساب التاني، وحطه جنب البوت مكان القديم."
    ),
    "src.too_long": "التراك ده {length} دقيقة، أكبر من الحد ({limit} دقيقة). اختار أغنية، مش ميكس.",
    "src.not_playable": "مش قادر أشغّل ده: {reason}",
    "src.drm": "التراك ده محمي بـ DRM على ساوند كلاود، مش بينزل.",
    "src.not_found_404": "اللينك ده مش موجود (404).",
    "src.nothing_on_link": "مفيش حاجة على اللينك ده.",
    "src.empty_playlist": "اللينك ده بلاي ليست فاضية.",
    "src.no_download_link": "yt-dlp مجابش لينك ينزّل منه.",
    "src.download_missing": "التنزيل خلص بس الملف مش موجود.",
    "src.file_gone": "الملف مش موجود ومفيش لينك أرجّعه منه.",
    "src.name_needs_pick": "الاسم لوحده محتاج اختيار من نتايج البحث.",
    "src.empty_query": "اكتب اسم أغنية أو لينك.",

    # ======================================================================
    # الطابور
    # ======================================================================
    "queue.empty": "الطابور فاضي.",
    "queue.header": "📜 الطابور ({count} تراك) — التكرار: {loop}",
    "queue.now": "▶️ {title}",
    "queue.next": "{index}. {title} — {duration}",
    "queue.more": "…و {count} كمان",
    "queue.ended": "خلص الطابور، خرجت من الفويس.",

    # ======================================================================
    # التحكم
    # ======================================================================
    "ctrl.skipped": "⏭ اتخطّت.",
    "ctrl.paused": "⏸ وقفت مؤقتاً.",
    "ctrl.resumed": "▶️ كملت.",
    "ctrl.stopped": "⏹ وقفت وخرجت من الفويس.",
    "ctrl.not_in_call": "أنا مش في فويس شات هنا.",
    "ctrl.no_active_call": "مفيش فويس شات شغال في الجروب. افتح واحد الأول.",
    "ctrl.nothing_playing": "مفيش حاجة بتتشغّل.",
    "ctrl.loop_usage": "استخدم: /loop off أو /loop one أو /loop all",
    "ctrl.loop_set": "🔁 التكرار: {mode}",
    "ctrl.loop_off": "مقفول",
    "ctrl.loop_one": "التراك ده",
    "ctrl.loop_all": "الطابور كله",
    "ctrl.shuffled": "🔀 خلطت الطابور.",
    "ctrl.cleared": "🧹 فضيت الطابور ({count} تراك).",

    # ======================================================================
    # اللي بيتشغّل دلوقتي
    # ======================================================================
    "np.card": "🎵 بيتشغّل دلوقتي\n{title}\n{details}",
    "np.details": "👤 {requester} · ⏱ {duration} · 🔁 {loop}",
    "np.nothing": "مفيش حاجة بتتشغّل.",
    "np.track_number": "#{number}",

    # ======================================================================
    # التصويت
    # ======================================================================
    "vote.disabled": "التصويت مقفول في الشات ده.",
    "vote.added": "🙋 صوتك اتسجل ({count}/{needed}).",
    "vote.already": "انت صوتت خلاص.",
    "vote.passed": "✅ التصويت نجح، بنتخطى.",

    # ======================================================================
    # الإعدادات
    # ======================================================================
    "settings.card": (
        "⚙️ إعدادات الشات\n"
        "⏱ أقصى مدة: {max_duration} دقيقة\n"
        "🗳 التصويت: {vote}\n"
        "📊 نسبة التصويت: {percent}%\n"
        "🎧 المصدر الافتراضي: {source}\n"
        "🌐 اللغة: {language}\n"
        "▶️ شغّلنا: {plays} تراك"
    ),
    "settings.set_max_usage": "استخدم: /setmax 20 (بالدقايق، من 1 لـ 180)",
    "settings.set_vote_usage": "استخدم: /setvote 60 (نسبة من 10 لـ 100) أو /setvote on|off",
    "settings.set_source_usage": "استخدم: /setsource soundcloud أو /setsource youtube أو /setsource radio",
    "settings.set_lang_usage": "استخدم: /setlang ar أو /setlang en",
    "settings.saved": "✅ اتحفظ: {name} = {value}",
    "settings.name_max": "أقصى مدة",
    "settings.name_votes": "التصويت",
    "settings.name_percent": "نسبة التصويت",
    "settings.name_source": "المصدر",
    "settings.name_language": "اللغة",
    "settings.source_soundcloud": "ساوند كلاود",
    "settings.source_radio": "راديو",
    "settings.source_youtube": "يوتيوب",
    "settings.set_source_no_cookies": (
        "مفيش cookies.txt جنب البوت، فمش هقدر أشغّل يوتيوب.\n"
        "حط الملف الأول (مصدّر من المتصفح بحساب جوجل تاني)، وبعدها /setsource youtube."
    ),

    # ======================================================================
    # البلاي ليست
    # ======================================================================
    "pl.usage": "استخدم: /saveplaylist اسم",
    "pl.saved": "💾 اتحفظت «{name}» وفيها {count} تراك.",
    "pl.empty": "الطابور فاضي، مفيش حاجة تتحفظ.",
    "pl.not_found": "مفيش بلاي ليست اسمها «{name}».",
    "pl.loaded": "📥 اتحمّلت «{name}» وفيها {count} تراك.",
    "pl.deleted": "🗑 اتمسحت «{name}».",
    "pl.list": "💾 البلاي ليستات ({count}):\n{lines}",
    "pl.none": "مفيش بلاي ليستات محفوظة في الشات ده.",
    "pl.item": "• {name} — {count} تراك",

    # ======================================================================
    # الصلاحيات
    # ======================================================================
    "perm.admins_only": "الأمر ده للمشرفين بس.",
    "perm.owner_only": "الأمر ده لمالك البوت بس.",
    "perm.sudo_only": "الأمر ده للسودو بس.",

    # ======================================================================
    # المالك والسودو
    # ======================================================================
    "admin.sudo_added": "✅ {name} بقى سودو.",
    "admin.sudo_removed": "🗑 {name} مش سودو خلاص.",
    "admin.sudo_missing": "مفيش سودو بالرقم ده.",
    "admin.sudo_list": "👑 السودو ({count}):\n{lines}",
    "admin.sudo_usage": "استخدم: /addsudo بالرد على رسالة الشخص، أو /addsudo 123456789",
    "admin.stats": (
        "📊 إحصائيات\n"
        "⏱ شغال من: {uptime}\n"
        "💬 جروبات: {chats}\n"
        "🎵 بيتشغّل دلوقتي: {playing}\n"
        "🗄 قاعدة البيانات: {database}\n"
        "🧠 الذاكرة: {memory}"
    ),
    "admin.uptime_hours": "{hours} ساعة و {minutes} دقيقة",
    "admin.uptime_minutes": "{minutes} دقيقة",
    "admin.memory_mb": "{value} ميجا",
    "admin.database_memory": "الذاكرة",

    # ======================================================================
    # الراديو
    # ======================================================================
    "radio.header": "📻 محطات الراديو — دوس على واحدة:",
    "radio.chosen": "📻 {name}",

    # ======================================================================
    # كارت الصورة
    # ======================================================================
    "card.now": "بيتشغّل دلوقتي",
    "card.requested_by": "طلبه: {name}",
    "card.source_soundcloud": "ساوند كلاود",
    "card.source_radio": "راديو",
    "card.source_file": "ملف",
    "card.source_telegram": "تليجرام",
    "card.source_url": "لينك",

    # ======================================================================
    # الأخطاء
    # ======================================================================
    "err.unknown": "حصلت مشكلة: {error}",
    "err.cfg.prefix": "مشكلة في الإعداد: {error}",
    "err.cfg.api_id_empty": "API_ID فاضي. انسخ .env.example لـ .env واملا القيم.",
    "err.cfg.api_id_number": "API_ID لازم يكون رقم (من my.telegram.org).",
    "err.cfg.ids": "{name} لازم يكون أرقام بس، لقيت {value}.",
    "err.cfg.ffmpeg": "{missing} مش موجود. سطّبه: sudo apt install -y ffmpeg",
    "err.cfg.bot_login": "تليجرام رفض دخول البوت ({error}). راجع BOT_TOKEN و API_ID و API_HASH.",
    "err.cfg.assistant_login": "تليجرام رفض دخول المساعد ({error}). شغّل make_session.py تاني.",
    "err.db.no_uri": "⚠️ مفيش MONGODB_URI، فالإعدادات هتتخزن في الذاكرة وبتضيع مع كل إعادة تشغيل.",
    "err.db.no_server": "⚠️ مش قادر أوصل لـ MongoDB، فهشتغل في الذاكرة لحد ما يرجع.",
    "err.thumbs_disabled": (
        "⚠️ الصور مقفولة: مفيش خط فيه عربي ولاتيني (سطّب fonts-dejavu-core) "
        "أو Pillow مش موجود. البوت شغال بالرسايل بس."
    ),
    "err.voice.no_call": "مفيش فويس شات شغال في الجروب. افتح واحد الأول.",
    "err.voice.cannot_join": "مش قادر أدخل الفويس شات.",

    # ======================================================================
    # أزرار وواجهة
    # ======================================================================
    "btn.pause": "⏸ وقف",
    "btn.resume": "▶️ كمّل",
    "btn.skip": "⏭ تخطي",
    "btn.stop": "⏹ وقف خالص",
    "btn.loop": "🔁 تكرار",
    "btn.queue": "📜 الطابور",
    "btn.close": "✖️ قفل",
    "btn.back": "↩️ رجوع",
    "btn.next": "التالي ▶",
    "btn.prev": "◀ السابق",
    "btn.help": "📖 الأوامر",
    "btn.add_group": "➕ ضيفني لجروب",
    "btn.language": "🌐 اللغة",
    "btn.source": "🎧 المصدر",
    "btn.vote": "🗳 التصويت",

    "start.title": "🎧 {name}",
    "start.body": (
        "بوت موسيقى للفويس شات.\n"
        "شغّال من {uptime}، وفي {chats} جروب، و{playing} بيتشغّل دلوقتي.\n\n"
        "ضيفني في جروب، وبعدها: /play اسم الأغنية"
    ),

    "help.title": "📖 الأوامر — {section}",
    "help.choose": "اختار قسم:",
    "help.section_play": "التشغيل",
    "help.section_controls": "التحكم",
    "help.section_queue": "الطابور",
    "help.section_playlists": "البلاي ليست",
    "help.section_settings": "الإعدادات",
    "help.section_admin": "الإدارة",
    "help.section_extra": "أوامر زيادة",
    "help.body_play": (
        "/play <اسم أو لينك> — بحث واختيار، أو تشغيل لينك على طول\n"
        "/play بالرد على ملف صوتي — يشغّل الملف نفسه\n"
        "/search <اسم> — نتايج البحث بس، من غير تشغيل\n"
        "/song <اسم> — ينزّل التراك ويبعتهولك ملف\n"
        "/radio — محطات راديو جاهزة"
    ),
    "help.body_controls": (
        "/pause و /resume — إيقاف مؤقت وتكملة\n"
        "/skip — تخطي (مشرف)\n"
        "/voteskip — تصويت على التخطي\n"
        "/stop أو /leave — وقف وخروج\n"
        "/np — كارت اللي بيتشغّل دلوقتي\n"
        "/volume 1-200 — مستوى الصوت\n"
        "/seek — مش مدعوم في نسخة py-tgcalls دي"
    ),
    "help.body_queue": (
        "/queue — الطابور بصفحات\n"
        "/loop off|one|all — التكرار\n"
        "/shuffle — خلط\n"
        "/clear — تفريغ الطابور والخروج"
    ),
    "help.body_playlists": (
        "/saveplaylist <اسم> — يحفظ اللي في الطابور\n"
        "/playlists — كل البلاي ليستات\n"
        "/loadplaylist <اسم> — يشغّل واحدة\n"
        "/delplaylist <اسم> — يمسحها"
    ),
    "help.body_settings": (
        "/settings — إعدادات الجروب بأزرار\n"
        "/setmax <دقايق> — أقصى مدة للتراك\n"
        "/setvote <نسبة|on|off> — التصويت\n"
        "/setsource soundcloud|youtube|radio — مصدر البحث\n"
        "/setlang ar|en — لغة البوت"
    ),
    "help.body_admin": (
        "/stats — حالة البوت\n"
        "/ping — سرعة الاستجابة\n"
        "/id — رقم الشات ورقمك\n"
        "/addsudo و /delsudo و /sudoers — السودو (للمالك)\n"
        "/reload — إعادة تحميل الأوامر (سودو)"
    ),
    "help.body_extra": (
        "/lyrics <اسم> — كلمات الأغنية\n"
        "/song <اسم> — تنزيل ملف\n"
        "/start — عن البوت"
    ),

    "settings.menu_title": "⚙️ إعدادات الجروب",
    "settings.menu_body": (
        "أقصى مدة: {max_duration} دقيقة\n"
        "التصويت: {vote} ({percent}%)\n"
        "المصدر: {source}\n"
        "اللغة: {language}\n"
        "التشغيلات: {plays}\n\n"
        "دوس على أي زرار تغيّره."
    ),
    "settings.toggled": "اتغيّر: {name} = {value}",
    "settings.admin_only_buttons": "الأزرار دي للمشرفين والسودو بس.",

    "queue.page": "صفحة {page}/{pages}",
    "queue.page_empty": "مفيش حاجة في الصفحة دي.",

    "ctl.card_gone": "الكارت ده قديم، استخدم /np.",
    "ctl.volume_set": "الصوت بقى {volume}.",
    "ctl.volume_usage": "استخدم: /volume من 1 لـ 200",
    "ctl.seek_unsupported": "التقديم جوه التراك مش مدعوم في نسخة py-tgcalls اللي شغّالة.",
    'ctl.muted': '🔇 صوت المساعد اتقفل.',
    'ctl.unmuted': '🔊 صوت المساعد رجع.',
    'ping.result': '🏓 {ms} مللي ثانية',
    'active.header': '🎵 شغّالين في {count} شات:',
    'active.item': '• {chat} — {title}',
    'active.none': 'مفيش حاجة بتتشغّل في أي شات.',
    'reload.done': '♻️ اتحمّلوا من جديد: {count}. اللي وقع: {failed}',
    'cookies.status': '🍪 الملف: {state}\nالمسار: {path}\nآخر تعديل: {age}\nيوتيوب: {entries} كوكي',
    'cookies.state_found': 'موجود',
    'cookies.state_missing': 'مش موجود',
    'cookies.saved': '✅ اتخزن {count} كوكي، منهم {youtube} ليوتيوب. يوتيوب شغّال دلوقتي.',
    'cookies.bad': 'الملف ده مش ملف كوكيز Netscape. صدّره بـ «Get cookies.txt LOCALLY» وابعته تاني.',
    'cookies.usage': 'رد على ملف cookies.txt بـ /cookies، أو ابعت /cookies لوحدها عشان تشوف الحالة.',
    'btn.autoleave': '🚪 خروج تلقائي',
    'auto.left': '🚪 الكول فضي، خرجت.',
    'song.usage': 'استخدم: /song اسم الأغنية — هنزّلها وأبعتهالك ملف.',
    'song.sending': 'بنزّل وببعته…',
    'song.too_big': 'الملف {size} ميجا، أكبر من الحد ({limit} ميجا).',
    'auth.added': '✅ {name} بقى يقدر يتحكم في التشغيل هنا.',
    'auth.removed': '🗑 {name} مابقاش متحكم.',
    'auth.usage': 'رد على رسالة الشخص بـ /auth، أو /auth 123456789. و/auth لوحدها بتعرض القايمة.',
    'auth.list': '👤 المصرح لهم ({count}):\n{lines}',
    'black.added': '🚫 الشات ده اتحظر: البوت مش هيشتغل فيه.',
    'black.removed': '✅ الشات ده اتفك حظره.',
    'black.usage': 'استخدم: /blacklist في الشات، أو /blacklist <chat_id>. و/whitelist بيفك الحظر.',
    'black.list': '🚫 الشاتات المحظورة ({count}):\n{lines}',
    'black.refused': '🚫 البوت موقوف في الشات ده.',
    'btn.cleanmode': '🧹 مسح تلقائي',
    'src.blocked_link': 'اللينك ده بيشاور على حاجة جوه الشبكة، ومش هفتحه.',
    'play.already': '«{title}» في الطابور خلاص.',
    'play.gave_up': 'أكتر من تراك مش راضي يتشغّل، فوقفت. جرّب تاني بعد شوية.',
    'play.slow_down': 'استنى {seconds} ثانية وبعدين جرّب تاني.',
}
