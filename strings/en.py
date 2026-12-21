"""Every string the bot says — English.

Same keys as ar.py, same sections, same order. If a key is missing here the
loader falls back to Arabic, so a missing line never crashes the bot.
"""

from __future__ import annotations

LANG = "en"
NAME = "English"

STRINGS: dict[str, str] = {
    # ======================================================================
    # Common
    # ======================================================================
    "common.on": "on",
    "common.off": "off",
    "common.unknown_user": "someone",
    "common.unknown_duration": "?",
    "common.untitled": "untitled",
    "common.minutes": "{value} min",
    "common.list_item": "• {text}",
    "common.bullet_line": "• {name} ({uid})",
    "common.yes": "yes",
    "common.no": "no",

    # ======================================================================
    # Commands and help
    # ======================================================================
    "cmd.start": (
        "Hey 👋\n"
        "I play music in group voice chats.\n\n"
        "Add me to a group, make me admin, start a voice chat, then:\n\n"
        "{usage}"
    ),
    "cmd.usage": (
        "▶️ /play song name or link\n"
        "⏭ /skip — skip (admins)\n"
        "🙋 /voteskip — vote to skip\n"
        "⏸ /pause — pause (admins)\n"
        "▶️ /resume — resume\n"
        "⏹ /stop — stop and leave\n"
        "🔁 /loop off|one|all — repeat\n"
        "🔀 /shuffle — shuffle the queue\n"
        "🧹 /clear — clear the queue\n"
        "📜 /queue — the queue\n"
        "🎵 /np — what is playing\n"
        "📻 /radio — radio stations\n"
        "💾 /saveplaylist name · /playlists · /loadplaylist · /delplaylist\n"
        "⚙️ /settings — chat settings"
    ),
    "cmd.id": "chat_id: `{chat}`\nuser_id: `{user}`",

    # ======================================================================
    # Playback and search
    # ======================================================================
    "play.empty_query": "Type /play followed by a song name or a link.",
    "play.searching": "Searching…",
    "play.no_results": "No results for «{query}».",
    "play.pick": "Pick one:",
    "play.pick_gone": "That choice is stale, send /play again.",
    "play.added": "Added to the queue: {title}\nPosition #{position}",
    "play.private_only": "I only work in groups. Add me to one first.",
    "play.telegram_title": "Telegram file",
    "play.file_downloading": "Downloading the file…",
    "play.file_ready": "File downloaded: {title}",
    "play.file_too_big": "That file is {size} MB, the limit is {limit} MB.",
    "play.choosing": "⏳ {title}",
    "play.chosen": "✅ {title}",

    # ======================================================================
    # Sources and the errors they raise
    # ======================================================================
    "src.yt_needs_cookies": (
        "YouTube needs cookies on this server.\n"
        "Put cookies.txt next to the bot (same folder as bot.py): export it with the "
        "\"Get cookies.txt LOCALLY\" browser extension, from a second Google account, "
        "not your main one.\n"
        "Without that file YouTube keeps refusing."
    ),
    "src.yt_cookies_rejected": (
        "YouTube rejected the cookies in cookies.txt (expired, or the account is blocked).\n"
        "Export the file again from the browser with the same second account and put it "
        "next to the bot, replacing the old one."
    ),
    "src.too_long": "That is {length} long, over the {limit} minute limit. Pick a single track.",
    "src.not_playable": "Can't play that: {reason}",
    "src.drm": "That track is DRM-protected on SoundCloud, so it cannot be downloaded.",
    "src.not_found_404": "That link does not exist (404).",
    "src.nothing_on_link": "Nothing was found at that link.",
    "src.empty_playlist": "That link is a playlist with nothing playable in it.",
    "src.no_download_link": "yt-dlp did not give me a link to download.",
    "src.download_missing": "The download finished but the file is not on disk.",
    "src.file_gone": "The file is gone and there is no link to fetch it again.",
    "src.name_needs_pick": "A bare name needs a pick from the search results.",
    "src.empty_query": "Give me a song name or a link.",

    # ======================================================================
    # Queue
    # ======================================================================
    "queue.empty": "The queue is empty.",
    "queue.header": "📜 Queue ({count} tracks) — loop: {loop}",
    "queue.now": "▶️ {title}",
    "queue.next": "{index}. {title} — {duration}",
    "queue.more": "…and {count} more",
    "queue.ended": "Queue finished, left the voice chat.",

    # ======================================================================
    # Controls
    # ======================================================================
    "ctrl.skipped": "⏭ Skipped.",
    "ctrl.paused": "⏸ Paused.",
    "ctrl.resumed": "▶️ Resumed.",
    "ctrl.stopped": "⏹ Stopped and left the voice chat.",
    "ctrl.not_in_call": "I'm not in a voice chat here.",
    "ctrl.no_active_call": "No voice chat is running in this group. Start one first.",
    "ctrl.nothing_playing": "Nothing is playing.",
    "ctrl.loop_usage": "Use: /loop off, /loop one or /loop all",
    "ctrl.loop_set": "🔁 Loop: {mode}",
    "ctrl.loop_off": "off",
    "ctrl.loop_one": "this track",
    "ctrl.loop_all": "the whole queue",
    "ctrl.shuffled": "🔀 Shuffled the queue.",
    "ctrl.cleared": "🧹 Cleared the queue ({count} tracks).",

    # ======================================================================
    # Now playing
    # ======================================================================
    "np.card": "🎵 Now playing\n{title}\n{details}",
    "np.details": "👤 {requester} · ⏱ {duration} · 🔁 {loop}",
    "np.nothing": "Nothing is playing.",
    "np.track_number": "#{number}",

    # ======================================================================
    # Votes
    # ======================================================================
    "vote.disabled": "Voting is off in this chat.",
    "vote.added": "🙋 Vote counted ({count}/{needed}).",
    "vote.already": "You already voted.",
    "vote.passed": "✅ Vote passed, skipping.",

    # ======================================================================
    # Settings
    # ======================================================================
    "settings.card": (
        "⚙️ Chat settings\n"
        "⏱ Max duration: {max_duration} min\n"
        "🗳 Vote skip: {vote}\n"
        "📊 Vote percent: {percent}%\n"
        "🎧 Default source: {source}\n"
        "🌐 Language: {language}\n"
        "▶️ Played: {plays} tracks"
    ),
    "settings.set_max_usage": "Use: /setmax 20 (minutes, 1 to 180)",
    "settings.set_vote_usage": "Use: /setvote 60 (10 to 100) or /setvote on|off",
    "settings.set_source_usage": "Use: /setsource soundcloud, /setsource youtube or /setsource radio",
    "settings.set_lang_usage": "Use: /setlang ar or /setlang en",
    "settings.saved": "✅ Saved: {name} = {value}",
    "settings.name_max": "max duration",
    "settings.name_votes": "vote skip",
    "settings.name_percent": "vote percent",
    "settings.name_source": "source",
    "settings.name_language": "language",
    "settings.source_soundcloud": "SoundCloud",
    "settings.source_radio": "radio",
    "settings.source_youtube": "YouTube",
    "settings.set_source_no_cookies": (
        "There is no cookies.txt next to the bot, so I cannot play YouTube.\n"
        "Put the file there first (exported from the browser with a second Google "
        "account), then /setsource youtube."
    ),

    # ======================================================================
    # Playlists
    # ======================================================================
    "pl.usage": "Use: /saveplaylist name",
    "pl.saved": "💾 Saved «{name}» with {count} tracks.",
    "pl.empty": "The queue is empty, nothing to save.",
    "pl.not_found": "No playlist called «{name}».",
    "pl.loaded": "📥 Loaded «{name}» with {count} tracks.",
    "pl.deleted": "🗑 Deleted «{name}».",
    "pl.list": "💾 Playlists ({count}):\n{lines}",
    "pl.none": "No playlists saved in this chat.",
    "pl.item": "• {name} — {count} tracks",

    # ======================================================================
    # Permissions
    # ======================================================================
    "perm.admins_only": "That command is for admins only.",
    "perm.owner_only": "That command is for the bot owner only.",
    "perm.sudo_only": "That command is for sudo users only.",

    # ======================================================================
    # Owner and sudo
    # ======================================================================
    "admin.sudo_added": "✅ {name} is now sudo.",
    "admin.sudo_removed": "🗑 {name} is no longer sudo.",
    "admin.sudo_missing": "No sudo user with that id.",
    "admin.sudo_list": "👑 Sudo users ({count}):\n{lines}",
    "admin.sudo_usage": "Use: /addsudo as a reply, or /addsudo 123456789",
    "admin.stats": (
        "📊 Stats\n"
        "⏱ Running for: {uptime}\n"
        "💬 Chats: {chats}\n"
        "🎵 Playing now: {playing}\n"
        "🗄 Database: {database}\n"
        "🧠 Memory: {memory}"
    ),
    "admin.uptime_hours": "{hours}h {minutes}m",
    "admin.uptime_minutes": "{minutes}m",
    "admin.memory_mb": "{value} MB",
    "admin.database_memory": "memory",

    # ======================================================================
    # Radio
    # ======================================================================
    "radio.header": "📻 Radio stations — tap one:",
    "radio.chosen": "📻 {name}",

    # ======================================================================
    # Card
    # ======================================================================
    "card.now": "NOW PLAYING",
    "card.requested_by": "asked by {name}",
    "card.source_soundcloud": "SoundCloud",
    "card.source_radio": "radio",
    "card.source_file": "file",
    "card.source_telegram": "Telegram",
    "card.source_url": "link",

    # ======================================================================
    # Errors
    # ======================================================================
    "err.unknown": "Something broke: {error}",
    "err.cfg.prefix": "Setup problem: {error}",
    "err.cfg.api_id_empty": "API_ID is empty. Copy .env.example to .env and fill it in.",
    "err.cfg.api_id_number": "API_ID must be a number (from my.telegram.org).",
    "err.cfg.ids": "{name} must contain numbers only, got {value}.",
    "err.cfg.ffmpeg": "{missing} not found. Install it: sudo apt install -y ffmpeg",
    "err.cfg.bot_login": "Telegram refused the bot login ({error}). Check BOT_TOKEN, API_ID and API_HASH.",
    "err.cfg.assistant_login": "Telegram refused the assistant login ({error}). Run make_session.py again.",
    "err.db.no_uri": "⚠️ No MONGODB_URI, so settings live in memory and are lost on restart.",
    "err.db.no_server": "⚠️ Cannot reach MongoDB, running in memory until it comes back.",
    "err.thumbs_disabled": (
        "⚠️ Cards are off: no font with both Arabic and Latin (install fonts-dejavu-core) "
        "or Pillow is missing. The bot keeps working with text only."
    ),
    "err.voice.no_call": "No voice chat is running in this group. Start one first.",
    "err.voice.cannot_join": "Could not join the voice chat.",

    # ======================================================================
    # Buttons and interface
    # ======================================================================
    "btn.pause": "⏸ Pause",
    "btn.resume": "▶️ Resume",
    "btn.skip": "⏭ Skip",
    "btn.stop": "⏹ Stop",
    "btn.loop": "🔁 Loop",
    "btn.queue": "📜 Queue",
    "btn.close": "✖️ Close",
    "btn.back": "↩️ Back",
    "btn.next": "Next ▶",
    "btn.prev": "◀ Prev",
    "btn.help": "📖 Commands",
    "btn.add_group": "➕ Add me to a group",
    "btn.language": "🌐 Language",
    "btn.source": "🎧 Source",
    "btn.vote": "🗳 Voting",

    "start.title": "🎧 {name}",
    "start.body": (
        "A music bot for voice chats.\n"
        "Up for {uptime}, in {chats} chats, {playing} playing right now.\n\n"
        "Add me to a group, then: /play a song name"
    ),

    "help.title": "📖 Commands — {section}",
    "help.choose": "Pick a section:",
    "help.section_play": "Playback",
    "help.section_controls": "Controls",
    "help.section_queue": "Queue",
    "help.section_playlists": "Playlists",
    "help.section_settings": "Settings",
    "help.section_admin": "Admin",
    "help.section_extra": "Extras",
    "help.body_play": (
        "/play <name or link> — search and pick, or play a link straight away\n"
        "/play replying to an audio file — plays that file\n"
        "/search <name> — results only, nothing played\n"
        "/song <name> — download the track and send it as a file\n"
        "/radio — ready-made radio stations"
    ),
    "help.body_controls": (
        "/pause and /resume\n"
        "/skip — skip (admin)\n"
        "/voteskip — vote to skip\n"
        "/stop or /leave — stop and leave\n"
        "/np — the now-playing card\n"
        "/volume 1-200 — volume level\n"
        "/seek — not supported by this py-tgcalls build"
    ),
    "help.body_queue": (
        "/queue — the queue, paginated\n"
        "/loop off|one|all\n"
        "/shuffle\n"
        "/clear — empty the queue and leave"
    ),
    "help.body_playlists": (
        "/saveplaylist <name> — save what is queued\n"
        "/playlists — all playlists\n"
        "/loadplaylist <name> — play one\n"
        "/delplaylist <name> — delete one"
    ),
    "help.body_settings": (
        "/settings — group settings as buttons\n"
        "/setmax <minutes> — longest track\n"
        "/setvote <percent|on|off>\n"
        "/setsource soundcloud|youtube|radio — search source\n"
        "/setlang ar|en — bot language"
    ),
    "help.body_admin": (
        "/stats — bot health\n"
        "/ping — response speed\n"
        "/id — chat id and yours\n"
        "/addsudo, /delsudo, /sudoers — sudo (owner)\n"
        "/reload — reload the command modules (sudo)"
    ),
    "help.body_extra": (
        "/lyrics <name> — song lyrics\n"
        "/song <name> — download a file\n"
        "/start — about the bot"
    ),

    "settings.menu_title": "⚙️ Group settings",
    "settings.menu_body": (
        "Max length: {max_duration} min\n"
        "Voting: {vote} ({percent}%)\n"
        "Source: {source}\n"
        "Language: {language}\n"
        "Plays: {plays}\n\n"
        "Tap a button to change it."
    ),
    "settings.toggled": "Changed: {name} = {value}",
    "settings.admin_only_buttons": "Those buttons are for admins and sudo only.",

    "queue.page": "page {page}/{pages}",
    "queue.page_empty": "Nothing on this page.",

    "ctl.card_gone": "That card is old, use /np.",
    "ctl.volume_set": "Volume is now {volume}.",
    "ctl.volume_usage": "Use: /volume between 1 and 200",
    "ctl.seek_unsupported": "Seeking inside a track is not supported by the py-tgcalls build in use.",
    'ctl.muted': '🔇 Assistant muted.',
    'ctl.unmuted': '🔊 Assistant unmuted.',
    'ping.result': '🏓 {ms} ms',
    'active.header': '🎵 Playing in {count} chats:',
    'active.item': '• {chat} — {title}',
    'active.none': 'Nothing is playing anywhere.',
    'reload.done': '♻️ Reloaded {count} modules. Failed: {failed}',
    'cookies.status': '🍪 File: {state}\nPath: {path}\nLast change: {age}\nYouTube: {entries} cookies',
    'cookies.state_found': 'present',
    'cookies.state_missing': 'missing',
    'cookies.saved': '✅ Saved {count} cookies, {youtube} of them for YouTube. YouTube works now.',
    'cookies.bad': 'That is not a Netscape cookie file. Export it with «Get cookies.txt LOCALLY» and send it again.',
    'cookies.usage': 'Reply to a cookies.txt file with /cookies, or send /cookies alone to see the status.',
    'btn.autoleave': '🚪 Auto-leave',
    'auto.left': '🚪 The call is empty, I left.',
    'song.usage': 'Use: /song a song name — I download it and send it as a file.',
    'song.sending': 'Downloading it, then sending…',
    'song.too_big': 'The file is {size} MB, over the {limit} MB limit.',
    'auth.added': '✅ {name} can control playback here now.',
    'auth.removed': '🗑 {name} can no longer control playback.',
    'auth.usage': "Reply to someone's message with /auth, or /auth 123456789. /auth alone lists them.",
    'auth.list': '👤 Authorised ({count}):\n{lines}',
    'black.added': '🚫 This chat is blacklisted: the bot will not work here.',
    'black.removed': '✅ This chat is no longer blacklisted.',
    'black.usage': 'Use: /blacklist inside the chat, or /blacklist <chat_id>. /whitelist lifts it.',
    'black.list': '🚫 Blacklisted chats ({count}):\n{lines}',
    'black.refused': '🚫 The bot is switched off in this chat.',
    'btn.cleanmode': '🧹 Auto-clean',
    'src.blocked_link': "That link points inside the network, so I won't open it.",
    'play.already': '“{title}” is already in the queue.',
    'play.gave_up': "Several tracks in a row wouldn't play, so I stopped. Try again in a bit.",
    'play.slow_down': 'Wait {seconds}s, then try again.',
}
