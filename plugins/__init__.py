"""تسجيل كل الأوامر."""

from __future__ import annotations

from helpers.context import Ctx
from helpers.decorators import set_blacklist_check, set_cleanmode_lookup

from . import start, play, controls, queue, votes, playlists, settings, admin, sudo, stats, tools


ORDER = ("start", "play", "controls", "queue", "votes", "playlists",
         "settings", "admin", "sudo", "stats", "tools")


def register_all(ctx: Ctx) -> None:
    set_blacklist_check(ctx.store.is_blacklisted)

    async def _clean_delay(chat_id: int):
        """ثواني المسح للشات، أو None لو المسح مقفول."""
        settings = await ctx.store.get_settings(chat_id)
        if not settings.get("cleanmode"):
            return None
        return max(0, int(settings.get("clean_delay", 30)))

    set_cleanmode_lookup(_clean_delay)
    start.register(ctx)
    play.register(ctx)
    controls.register(ctx)
    queue.register(ctx)
    votes.register(ctx)
    playlists.register(ctx)
    settings.register(ctx)
    admin.register(ctx)
    sudo.register(ctx)
    stats.register(ctx)
    tools.register(ctx)
