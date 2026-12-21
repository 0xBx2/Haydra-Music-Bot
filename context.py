"""كل حاجة الهاندلرز محتاجينها، في صندوق واحد.

بدل ما كل دالة تستقبل عشر باراميترز، بنمرر Ctx واحد. ده بيخلّي
تسجيل الأوامر في bot.py سطرين، والاختبار أسهل.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from pyrogram import Client

from calls import VoiceChat
from config import Config
from permissions import Permissions
from player import Player
from sources import Candidate
from storage import Storage
from thumbs import Thumbnails


@dataclass
class Pending:
    """نتايج بحث مستنية المستخدم يختار منها."""

    chat_id: int
    candidates: list[Candidate]
    created: float = field(default_factory=time.time)


@dataclass
class Ctx:
    bot: Client
    assistant: Client
    config: Config
    store: Storage
    voice: VoiceChat
    player: Player
    perms: Permissions
    thumbs: Thumbnails
    started_at: float = field(default_factory=time.time)
    pending: dict[str, Pending] = field(default_factory=dict)

    def remember(self, key: str, chat_id: int, candidates: list[Candidate]) -> None:
        self.pending[key] = Pending(chat_id=chat_id, candidates=candidates)
        # نمسح القديم عشان الذاكرة ماتكبرش
        now = time.time()
        for old in [k for k, p in self.pending.items() if now - p.created > 600]:
            self.pending.pop(old, None)
