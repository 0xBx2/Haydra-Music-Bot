"""مين مسموحله يعمل إيه.

تلات طبقات:

  مالك (OWNER_ID)                كل حاجة، في أي جروب
  سودو (SUDO_USERS أو /addsudo)  أوامر المالك، في أي جروب
  مشرف الجروب                    يتحكم في التشغيل في جروبه هو بس

أي حد تاني: يشغّل، يشوف الطابور، ويصوّت. مش أكتر.
"""

from __future__ import annotations

import logging

from pyrogram import Client, enums

from core.storage import Storage

log = logging.getLogger(__name__)

ADMIN_STATUSES = (enums.ChatMemberStatus.ADMINISTRATOR, enums.ChatMemberStatus.OWNER)


class Permissions:
    def __init__(self, bot: Client, store: Storage, owner_id: int | None,
                 extra_sudo: list[int] | None = None) -> None:
        self._bot = bot
        self._store = store
        self._owner_id = owner_id
        self._extra_sudo = set(extra_sudo or [])

    def is_owner(self, user_id: int) -> bool:
        return self._owner_id is not None and user_id == self._owner_id

    async def is_sudo(self, user_id: int) -> bool:
        if self.is_owner(user_id):
            return True
        if user_id in self._extra_sudo:
            return True
        return user_id in await self._store.list_sudo()

    async def is_chat_admin(self, chat_id: int, user_id: int) -> bool:
        try:
            member = await self._bot.get_chat_member(chat_id, user_id)
        except Exception as exc:
            # مش قادر أسأل (البوت مش أدمن، أو الشات غريب) -> مفيش صلاحية
            log.info("admin check failed in %s: %s", chat_id, type(exc).__name__)
            return False
        return member.status in ADMIN_STATUSES

    async def is_authorised(self, chat_id: int, user_id: int) -> bool:
        """مصرّح له في الجروب ده تحديدًا، من غير ما يبقى أدمن."""
        return user_id in await self._store.list_auth(chat_id)

    async def can_control(self, chat_id: int, user_id: int) -> bool:
        """يتحكم في التشغيل: تخطي، وقف، تكرار...

        تلات طبقات: سودو، أو أدمن الجروب، أو واحد من المصرح لهم فيه.
        """
        if await self.is_sudo(user_id):
            return True
        if await self.is_authorised(chat_id, user_id):
            return True
        return await self.is_chat_admin(chat_id, user_id)
