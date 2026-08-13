"""
Mongo layer. One document per (user_id, pack_type) tracks the currently
"active" pack the user is kanging into, plus how many stickers are in it.

pack_type is one of: "static", "animated", "video"
Telegram requires each sticker pack to be homogeneous (all static, all
animated (.tgs), or all video (.webm)) -- you cannot mix types in one pack.
So we keep up to 3 active packs per user, one per type, and roll a fresh
pack whenever the active one hits MAX_STICKERS_PER_PACK, or was deleted.
"""

import time
from motor.motor_asyncio import AsyncIOMotorClient
from bot.config import MONGO_URI, MONGO_DB_NAME

_client = AsyncIOMotorClient(MONGO_URI)
db = _client[MONGO_DB_NAME]

packs_col = db["packs"]           # active pack per (user_id, pack_type)
users_col = db["users"]           # simple user registry, optional stats


async def get_active_pack(user_id: int, pack_type: str):
    return await packs_col.find_one({"user_id": user_id, "pack_type": pack_type})


async def set_active_pack(user_id: int, pack_type: str, pack_name: str, pack_title: str, count: int = 0):
    await packs_col.update_one(
        {"user_id": user_id, "pack_type": pack_type},
        {
            "$set": {
                "pack_name": pack_name,
                "pack_title": pack_title,
                "count": count,
                "updated_at": time.time(),
            }
        },
        upsert=True,
    )


async def increment_pack_count(user_id: int, pack_type: str):
    await packs_col.update_one(
        {"user_id": user_id, "pack_type": pack_type},
        {"$inc": {"count": 1}, "$set": {"updated_at": time.time()}},
    )


async def clear_active_pack(user_id: int, pack_type: str):
    """
    Called when we detect the pack no longer exists on Telegram's side
    (i.e. the user deleted it). Removing our record means the next kang
    will fall through to creating a brand new pack.
    """
    await packs_col.delete_one({"user_id": user_id, "pack_type": pack_type})


async def touch_user(user_id: int, username: str = None, first_name: str = None):
    await users_col.update_one(
        {"user_id": user_id},
        {"$set": {"username": username, "first_name": first_name, "last_seen": time.time()}},
        upsert=True,
    )
