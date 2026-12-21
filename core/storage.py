"""كل حاجة المفروض تفضل موجودة بعد إعادة التشغيل.

تلات collections:

    chats      {"_id": chat_id, "settings": {...}, "plays": 3, "last_track": ...}
    playlists  {"_id": "chat:name", "chat_id": ..., "name": ..., "tracks": [...]}
    sudoers    {"_id": user_id, "name": ...}

قاعدتين الملف ده بيمشي عليهم:

  * قاعدة البيانات مش بتوقف البوت. من غير MONGODB_URI، أو لو السيرفر مش
    راد، نفس الدوال بتشتغل على dict في الذاكرة.
  * باقي البوت مش عارف هو بيكلم مين فيهم.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ReturnDocument

from helpers import i18n
from core.sources import Track

log = logging.getLogger(__name__)

DATABASE_NAME = "haydra_music"
BLACKLIST = "blacklist"
CHATS = "chats"
PLAYLISTS = "playlists"
SUDOERS = "sudoers"

# إعدادات الشات الافتراضية. أي جروب لسه متسجل بياخد القيم دي.
DEFAULT_SETTINGS: dict[str, Any] = {
    "max_duration_min": 15,
    "vote_skip": True,
    "vote_percent": 60,
    "source": "soundcloud",  # soundcloud | radio | youtube
    "autoleave": True,  # يخرج لوحده لما الكول يفضى
    "cleanmode": False,  # يمسح أمر المستخدم بعد ما يتنفذ
    "clean_delay": 30,  # ثواني قبل المسح
    "language": "ar",  # ar | en — ملف في strings/
}

# التنبيهات دي بتظهر في الكونسول وقت التشغيل، قبل ما نعرف لغة أي شات،
# فبتطلع بلغة البوت الافتراضية.
NO_URI_KEY = "err.db.no_uri"
NO_SERVER_KEY = "err.db.no_server"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def track_to_doc(track: Track) -> dict[str, Any]:
    return {
        "title": track.title,
        "target": track.target,
        "source": track.source,
        "duration": track.duration,
        "webpage": track.webpage,
        "artwork": track.artwork,
    }


def track_from_doc(doc: dict[str, Any]) -> Track:
    return Track(
        title=doc.get("title", "بدون اسم"),
        target=doc.get("target", ""),
        source=doc.get("source", "url"),
        duration=int(doc.get("duration") or 0),
        webpage=doc.get("webpage", ""),
        artwork=doc.get("artwork", ""),
    )


class Storage:
    def __init__(self, uri: str | None) -> None:
        self._uri = uri
        self._client: AsyncIOMotorClient | None = None
        self._db = None
        self.connected = False
        self._memory: dict[str, dict] = {"chats": {}, "playlists": {}, "sudoers": {},
                                  "blacklist": set()}

    # ---------- الاتصال ----------

    async def connect(self) -> bool:
        if not self._uri:
            log.warning(i18n.default()(NO_URI_KEY))
            return False
        try:
            client = AsyncIOMotorClient(self._uri, serverSelectionTimeoutMS=4000)
            await client.admin.command("ping")
        except Exception as exc:  # لينك غلط، شبكة، باسورد...
            log.warning("%s (%s)", i18n.default()(NO_SERVER_KEY), type(exc).__name__)
            return False

        self._client = client
        self._db = client[DATABASE_NAME]
        self.connected = True
        log.info("MongoDB connected, database %s", DATABASE_NAME)
        return True

    async def close(self) -> None:
        if self._client is not None:
            self._client.close()

    def backend(self) -> str:
        return "MongoDB" if self.connected else i18n.default()("admin.database_memory")

    # ---------- الشات والإعدادات ----------

    async def get_chat(self, chat_id: int) -> dict[str, Any]:
        if not self.connected:
            return dict(self._memory["chats"].get(chat_id, {}))
        return await self._db[CHATS].find_one({"_id": chat_id}) or {}

    async def get_settings(self, chat_id: int) -> dict[str, Any]:
        """إعدادات الشات مدموجة مع الافتراضي، فمافيش مفتاح ناقص."""
        doc = await self.get_chat(chat_id)
        settings = dict(DEFAULT_SETTINGS)
        settings.update(doc.get("settings") or {})
        return settings

    async def update_settings(self, chat_id: int, **fields: Any) -> dict[str, Any]:
        """حدّث مفاتيح إعدادات واحدة واحدة، من غير ما تمسح الباقي."""
        if not self.connected:
            doc = self._memory["chats"].setdefault(chat_id, {})
            settings = doc.setdefault("settings", {})
            settings.update(fields)
            return {**DEFAULT_SETTINGS, **settings}

        await self._db[CHATS].update_one(
            {"_id": chat_id},
            {"$set": {f"settings.{key}": value for key, value in fields.items()},
             "$setOnInsert": {"created_at": _now()}},
            upsert=True,
        )
        return await self.get_settings(chat_id)

    async def bump_plays(self, chat_id: int, title: str) -> int:
        if not self.connected:
            doc = self._memory["chats"].setdefault(chat_id, {})
            doc["plays"] = int(doc.get("plays", 0)) + 1
            doc["last_track"] = title
            return doc["plays"]

        doc = await self._db[CHATS].find_one_and_update(
            {"_id": chat_id},
            {"$inc": {"plays": 1},
             "$set": {"last_track": title, "last_played_at": _now()},
             "$setOnInsert": {"created_at": _now()}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(doc.get("plays", 1))

    # ---------- الحظر ----------

    async def blacklist(self, chat_id: int) -> None:
        if not self.connected:
            self._memory.setdefault("blacklist", set()).add(int(chat_id))
            return
        await self._db[BLACKLIST].update_one(
            {"_id": int(chat_id)}, {"$set": {"at": _now()}}, upsert=True
        )

    async def unblacklist(self, chat_id: int) -> bool:
        if not self.connected:
            found = self._memory.setdefault("blacklist", set())
            if int(chat_id) in found:
                found.discard(int(chat_id))
                return True
            return False
        result = await self._db[BLACKLIST].delete_one({"_id": int(chat_id)})
        return bool(result.deleted_count)

    async def is_blacklisted(self, chat_id: int) -> bool:
        if not self.connected:
            return int(chat_id) in self._memory.get("blacklist", set())
        return await self._db[BLACKLIST].find_one({"_id": int(chat_id)}) is not None

    async def list_blacklisted(self) -> list[int]:
        if not self.connected:
            return sorted(self._memory.get("blacklist", set()))
        cursor = self._db[BLACKLIST].find({})
        return sorted([int(doc["_id"]) async for doc in cursor])

    # ---------- المصريح لهم في الجروب ----------

    async def add_auth(self, chat_id: int, user_id: int, name: str = "") -> None:
        """مستخدم مسموح له يتحكم في التشغيل من غير ما يبقى أدمن."""
        if not self.connected:
            doc = self._memory["chats"].setdefault(chat_id, {})
            people = doc.setdefault("auth", {})
            people[str(user_id)] = name
            return
        await self._db[CHATS].update_one(
            {"_id": chat_id},
            {"$set": {f"auth.{user_id}": name}, "$setOnInsert": {"created_at": _now()}},
            upsert=True,
        )

    async def remove_auth(self, chat_id: int, user_id: int) -> bool:
        if not self.connected:
            doc = self._memory["chats"].setdefault(chat_id, {})
            return doc.setdefault("auth", {}).pop(str(user_id), None) is not None
        result = await self._db[CHATS].update_one(
            {"_id": chat_id}, {"$unset": {f"auth.{user_id}": ""}}
        )
        return bool(result.modified_count)

    async def list_auth(self, chat_id: int) -> dict[int, str]:
        doc = await self.get_chat(chat_id)
        return {int(uid): name for uid, name in (doc.get("auth") or {}).items()}

    # ---------- السودو ----------

    async def add_sudo(self, user_id: int, name: str = "") -> None:
        if not self.connected:
            self._memory["sudoers"][user_id] = {"name": name}
            return
        await self._db[SUDOERS].update_one(
            {"_id": user_id},
            {"$set": {"name": name}, "$setOnInsert": {"added_at": _now()}},
            upsert=True,
        )

    async def remove_sudo(self, user_id: int) -> bool:
        if not self.connected:
            return self._memory["sudoers"].pop(user_id, None) is not None
        result = await self._db[SUDOERS].delete_one({"_id": user_id})
        return result.deleted_count > 0

    async def list_sudo(self) -> dict[int, str]:
        if not self.connected:
            return {uid: doc.get("name", "") for uid, doc in self._memory["sudoers"].items()}
        return {
            doc["_id"]: doc.get("name", "")
            async for doc in self._db[SUDOERS].find({})
        }

    # ---------- البلاي ليست ----------

    async def save_playlist(self, chat_id: int, name: str, tracks: list[Track]) -> int:
        key = f"{chat_id}:{name.lower()}"
        docs = [track_to_doc(track) for track in tracks]
        if not self.connected:
            self._memory["playlists"][key] = {"chat_id": chat_id, "name": name, "tracks": docs}
            return len(docs)

        await self._db[PLAYLISTS].update_one(
            {"_id": key},
            {"$set": {"chat_id": chat_id, "name": name, "tracks": docs},
             "$setOnInsert": {"created_at": _now()}},
            upsert=True,
        )
        return len(docs)

    async def get_playlist(self, chat_id: int, name: str) -> list[Track] | None:
        key = f"{chat_id}:{name.lower()}"
        if not self.connected:
            doc = self._memory["playlists"].get(key)
        else:
            doc = await self._db[PLAYLISTS].find_one({"_id": key})
        if not doc:
            return None
        return [track_from_doc(item) for item in doc.get("tracks", [])]

    async def list_playlists(self, chat_id: int) -> list[tuple[str, int]]:
        """[(الاسم، عدد التراكات)]"""
        if not self.connected:
            return [
                (doc["name"], len(doc.get("tracks", [])))
                for doc in self._memory["playlists"].values()
                if doc.get("chat_id") == chat_id
            ]
        return [
            (doc.get("name", ""), len(doc.get("tracks", [])))
            async for doc in self._db[PLAYLISTS].find({"chat_id": chat_id})
        ]

    async def delete_playlist(self, chat_id: int, name: str) -> bool:
        key = f"{chat_id}:{name.lower()}"
        if not self.connected:
            return self._memory["playlists"].pop(key, None) is not None
        result = await self._db[PLAYLISTS].delete_one({"_id": key})
        return result.deleted_count > 0

    # ---------- إحصائيات ----------

    async def counts(self) -> dict[str, int]:
        if not self.connected:
            return {
                "chats": len(self._memory["chats"]),
                "playlists": len(self._memory["playlists"]),
                "sudoers": len(self._memory["sudoers"]),
            }
        return {
            "chats": await self._db[CHATS].count_documents({}),
            "playlists": await self._db[PLAYLISTS].count_documents({}),
            "sudoers": await self._db[SUDOERS].count_documents({}),
        }
