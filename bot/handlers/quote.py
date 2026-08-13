"""
/q     -- turns the replied-to message into a quote sticker (sender bubble
           + pfp), Telegram-quote style.
/q r   -- same, but also renders the message *that was being replied to*
           as a nested quoted block inside the bubble (like Telegram's own
           reply-preview UI).

Both require the command to be used as a reply to the message you want
turned into a sticker.
"""

import io
import tempfile
import os

from telegram import Update
from telegram.ext import ContextTypes

from bot.utils.quote_render import compose_quote_sticker


async def _fetch_pfp(context: ContextTypes.DEFAULT_TYPE, user_id: int):
    """Downloads the user's current profile photo as a PIL-compatible file
    object, or returns None if they don't have one / it can't be fetched."""
    from PIL import Image

    try:
        photos = await context.bot.get_user_profile_photos(user_id, limit=1)
        if not photos or photos.total_count == 0:
            return None
        file_id = photos.photos[0][-1].file_id  # largest size
        tg_file = await context.bot.get_file(file_id)
        buf = io.BytesIO()
        await tg_file.download_to_memory(out=buf)
        buf.seek(0)
        return Image.open(buf).convert("RGBA")
    except Exception:  # noqa: BLE001
        return None


def _display_name(user) -> str:
    if user is None:
        return "Unknown"
    name = user.first_name or ""
    if user.last_name:
        name = f"{name} {user.last_name}".strip()
    return name or (user.username or "Unknown")


async def quote_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    target = message.reply_to_message

    if target is None:
        await message.reply_text(
            "Reply to a message with /q to turn it into a quote sticker.\n"
            "Use /q r to also include the message it was replying to."
        )
        return

    include_parent_reply = bool(context.args) and context.args[0].lower() == "r"

    text = target.text or target.caption or ""
    entities = list(target.entities or target.caption_entities or [])
    sender = target.from_user

    if not text.strip():
        await message.reply_text("That message doesn't have any text to quote.")
        return

    reply_name = None
    reply_text = None
    if include_parent_reply and target.reply_to_message is not None:
        parent = target.reply_to_message
        reply_name = _display_name(parent.from_user)
        reply_text = parent.text or parent.caption or "[media]"

    status = await message.reply_text("Rendering...")

    pfp_image = await _fetch_pfp(context, sender.id) if sender else None

    sticker_img = compose_quote_sticker(
        sender_name=_display_name(sender),
        sender_user_id=sender.id if sender else 0,
        text=text,
        entities=entities,
        pfp_image=pfp_image,
        reply_name=reply_name,
        reply_text=reply_text,
    )

    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        sticker_img.save(tmp_path, "PNG")
        with open(tmp_path, "rb") as f:
            await message.reply_sticker(sticker=f)
        await status.delete()
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)
