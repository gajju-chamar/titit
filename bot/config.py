import os
from dotenv import load_dotenv

load_dotenv()


def _get_int(name: str, default: int = 0) -> int:
    val = os.environ.get(name)
    try:
        return int(val) if val else default
    except ValueError:
        return default


def _get_id_list(name: str) -> set:
    val = os.environ.get(name, "")
    ids = set()
    for part in val.split(","):
        part = part.strip()
        if part.isdigit():
            ids.add(int(part))
    return ids


BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

MONGO_URI = os.environ.get("MONGO_URI", "")
MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "kangbot")

OWNER_ID = _get_int("OWNER_ID")
SUDO_USERS = _get_id_list("SUDO_USERS") | ({OWNER_ID} if OWNER_ID else set())

MAX_STICKERS_PER_PACK = _get_int("MAX_STICKERS_PER_PACK", 120)

if not BOT_TOKEN:
    raise RuntimeError(
        "Missing BOT_TOKEN. Set it as an environment variable "
        "(or in a local .env file copied from .env.example). Get one from @BotFather."
    )

if not MONGO_URI:
    raise RuntimeError(
        "Missing MONGO_URI. Set it as an environment variable "
        "(or in a local .env file copied from .env.example)."
    )
