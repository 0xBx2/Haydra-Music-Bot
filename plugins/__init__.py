"""تسجيل كل الأوامر."""

from __future__ import annotations

from helpers.context import Ctx
from helpers.decorators import set_blacklist_check

from . import start, play, controls, queue, votes, playlists, settings, admin, sudo, stats, tools


ORDER = ("start", "play", "controls", "queue", "votes", "playlists",
         "settings", "admin", "sudo", "stats", "tools")


def register_all(ctx: Ctx) -> None:
    set_blacklist_check(ctx.store.is_blacklisted)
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
