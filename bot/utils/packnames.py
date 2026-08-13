"""
Generates unique, deterministic-but-collision-safe sticker pack short names.

Telegram pack short_name rules: must be unique bot-wide across ALL of
Telegram, 1-64 chars, alphanumeric + underscores, must end with
"_by_<bot_username>".
"""

import time
import re


def _clean(text: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]", "", text or "")
    return text[:20] or "user"


def make_pack_name(user_id: int, pack_type: str, bot_username: str, index: int) -> str:
    """
    index lets us roll to pack #2, #3... when a pack fills up or was deleted.
    Example: kang_static_123456789_1_by_MyKangBot
    """
    suffix = f"_by_{bot_username}"
    base = f"kang_{pack_type}_{user_id}_{index}"
    max_base_len = 64 - len(suffix)
    return base[:max_base_len] + suffix


def make_pack_title(first_name: str, pack_type: str, index: int) -> str:
    label = {"static": "", "animated": "Animated ", "video": "Video "}.get(pack_type, "")
    name = _clean(first_name) or "User"
    suffix = f" Vol.{index}" if index > 1 else ""
    return f"{name}'s {label}Kang Pack{suffix}"[:64]
