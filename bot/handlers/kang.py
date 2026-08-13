"""
/kang (and short alias /k) -- steals whatever the replied-to message
contains and adds it to the invoking user's sticker pack, auto-creating a
fresh pack when there isn't an active one yet or when the previous one was
deleted out from under us.

Supported source media (anything the replied message can be):
  - existing sticker: static (.webp), animated (.tgs), or video (.webm)
    -> re-kanged as-is into the matching pack type
  - photo                       -> converted to PNG -> static pack
  - image document (image/*)    -> converted to PNG -> static pack
  - animation (gif/mp4-as-gif)  -> converted to VP9 webm -> video pack
  - video                       -> converted to VP9 webm -> video pack

Usage:
  Reply to any of the above with:  /kang
  Optionally give custom emoji:    /kang 😂🔥
"""

import os
import tempfile
import shutil

from telegram import Update, InputSticker
from telegram.constants import StickerFormat
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from bot import database as db
from bot.config import MAX_STICKERS_PER_PACK
from bot.utils import media as media_utils
from bot.utils.packnames import make_pack_name, make_pack_title

DEFAULT_EMOJI = "🤔"


async def _resolve_source(update: Update, context: ContextTypes.DEFAULT_TYPE, workdir: str):
    """
    Figures out what kind of media the replied message contains, downloads
    it, converts it if necessary, and returns (local_path, pack_type,
    telegram_sticker_format) ready to hand to InputSticker.
    Returns None if there's nothing kang-able.
    """
    msg = update.effective_message.reply_to_message
    if msg is None:
        return None

    bot = context.bot

    if msg.sticker:
        s = msg.sticker
        file = await bot.get_file(s.file_id)
        if s.is_animated:
            path = os.path.join(workdir, "src.tgs")
            await file.download_to_drive(path)
            return path, "animated", StickerFormat.ANIMATED
        elif s.is_video:
            path = os.path.join(workdir, "src.webm")
            await file.download_to_drive(path)
            return path, "video", StickerFormat.VIDEO
        else:
            raw = os.path.join(workdir, "src_raw")
            await file.download_to_drive(raw)
            out = os.path.join(workdir, "out.png")
            media_utils.convert_image_to_sticker_png(raw, out)
            return out, "static", StickerFormat.STATIC

    if msg.photo:
        largest = msg.photo[-1]
        file = await bot.get_file(largest.file_id)
        raw = os.path.join(workdir, "src_raw.jpg")
        await file.download_to_drive(raw)
        out = os.path.join(workdir, "out.png")
        media_utils.convert_image_to_sticker_png(raw, out)
        return out, "static", StickerFormat.STATIC

    if msg.document and msg.document.mime_type:
        mime = msg.document.mime_type
        if mime.startswith("image/") and "gif" not in mime:
            file = await bot.get_file(msg.document.file_id)
            raw = os.path.join(workdir, "src_raw")
            await file.download_to_drive(raw)
            out = os.path.join(workdir, "out.png")
            media_utils.convert_image_to_sticker_png(raw, out)
            return out, "static", StickerFormat.STATIC
        if mime.startswith("video/") or "gif" in mime:
            file = await bot.get_file(msg.document.file_id)
            raw = os.path.join(workdir, "src_raw")
            await file.download_to_drive(raw)
            out = os.path.join(workdir, "out.webm")
            media_utils.convert_video_to_video_sticker(raw, out)
            return out, "video", StickerFormat.VIDEO

    if msg.animation:
        file = await bot.get_file(msg.animation.file_id)
        raw = os.path.join(workdir, "src_raw.mp4")
        await file.download_to_drive(raw)
        out = os.path.join(workdir, "out.webm")
        media_utils.convert_video_to_video_sticker(raw, out)
        return out, "video", StickerFormat.VIDEO

    if msg.video:
        file = await bot.get_file(msg.video.file_id)
        raw = os.path.join(workdir, "src_raw.mp4")
        await file.download_to_drive(raw)
        out = os.path.join(workdir, "out.webm")
        media_utils.convert_video_to_video_sticker(raw, out)
        return out, "video", StickerFormat.VIDEO

    return None


async def _ensure_pack(context: ContextTypes.DEFAULT_TYPE, user_id: int, first_name: str,
                        pack_type: str, sticker_format: str):
    """
    Returns a pack_name guaranteed to currently exist on Telegram's side and
    have room for at least one more sticker. Creates one if none is active,
    rolls to a fresh volume if the active one is full, and transparently
    recovers if the active one was deleted by the user.
    """
    bot = context.bot
    bot_username = (await bot.get_me()).username

    record = await db.get_active_pack(user_id, pack_type)

    if record is not None:
        # Verify it still exists on Telegram's side -- the user may have
        # deleted the pack via @Stickers, in which case we roll a new one.
        try:
            existing = await bot.get_sticker_set(record["pack_name"])
            if existing.sticker_count >= MAX_STICKERS_PER_PACK:
                record = None  # full -> roll to a new volume
            else:
                return record["pack_name"], record["pack_title"], False
        except BadRequest:
            await db.clear_active_pack(user_id, pack_type)
            record = None

    # Need a brand new pack. Figure out the next free volume index by
    # probing pack names until we find one Telegram doesn't already have
    # (handles both "never had a pack" and "rolling past a full one").
    index = 1
    while True:
        candidate_name = make_pack_name(user_id, pack_type, bot_username, index)
        try:
            await bot.get_sticker_set(candidate_name)
            index += 1  # taken, try next volume
        except BadRequest:
            break  # free name found

    pack_name = make_pack_name(user_id, pack_type, bot_username, index)
    pack_title = make_pack_title(first_name, pack_type, index)
    return pack_name, pack_title, True


async def kang_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user

    if message.reply_to_message is None:
        await message.reply_text(
            "Reply to a sticker, photo, gif, or video with /kang to steal it."
        )
        return

    await db.touch_user(user.id, user.username, user.first_name)

    emojis = "".join(context.args) if context.args else None

    workdir = tempfile.mkdtemp(prefix="kang_")
    try:
        resolved = await _resolve_source(update, context, workdir)
        if resolved is None:
            await message.reply_text(
                "I don't know how to kang that. Reply to a sticker, photo, gif, or video."
            )
            return

        local_path, pack_type, sticker_format = resolved

        # carry over emoji from the source sticker if the user didn't specify any
        if emojis is None and message.reply_to_message.sticker:
            emojis = message.reply_to_message.sticker.emoji or DEFAULT_EMOJI
        emojis = emojis or DEFAULT_EMOJI
        # Telegram wants a list of individual emoji (up to 20). This is a
        # simple per-codepoint split -- good enough for plain emoji strings
        # like "😂🔥"; ZWJ-joined compound emoji aren't split apart.
        emoji_list = [c for c in emojis if c.strip()][:20] or [DEFAULT_EMOJI]

        status = await message.reply_text("Kanging...")

        pack_name, pack_title, needs_create = await _ensure_pack(
            context, user.id, user.first_name or "User", pack_type, sticker_format
        )

        with open(local_path, "rb") as f:
            sticker_input = InputSticker(sticker=f, emoji_list=emoji_list, format=sticker_format)

            if needs_create:
                await context.bot.create_new_sticker_set(
                    user_id=user.id,
                    name=pack_name,
                    title=pack_title,
                    stickers=[sticker_input],
                )
                await db.set_active_pack(user.id, pack_type, pack_name, pack_title, count=1)
            else:
                try:
                    await context.bot.add_sticker_to_set(
                        user_id=user.id,
                        name=pack_name,
                        sticker=sticker_input,
                    )
                    await db.increment_pack_count(user.id, pack_type)
                except BadRequest as e:
                    if "STICKERSET_INVALID" in str(e) or "not found" in str(e).lower():
                        # Pack vanished between our check and this call
                        # (deleted right now) -- recreate transparently.
                        await db.clear_active_pack(user.id, pack_type)
                        f.seek(0)
                        sticker_input = InputSticker(sticker=f, emoji_list=emoji_list, format=sticker_format)
                        new_index = 1
                        bot_username = (await context.bot.get_me()).username
                        while True:
                            candidate = make_pack_name(user.id, pack_type, bot_username, new_index)
                            try:
                                await context.bot.get_sticker_set(candidate)
                                new_index += 1
                            except BadRequest:
                                break
                        pack_name = make_pack_name(user.id, pack_type, bot_username, new_index)
                        pack_title = make_pack_title(user.first_name or "User", pack_type, new_index)
                        await context.bot.create_new_sticker_set(
                            user_id=user.id,
                            name=pack_name,
                            title=pack_title,
                            stickers=[sticker_input],
                        )
                        await db.set_active_pack(user.id, pack_type, pack_name, pack_title, count=1)
                    else:
                        raise

        pack_link = f"https://t.me/addstickers/{pack_name}"
        await status.edit_text(f"Kanged! [Open pack]({pack_link})", parse_mode="Markdown", disable_web_page_preview=False)

    except BadRequest as e:
        await message.reply_text(f"Telegram rejected that sticker: {e}")
    except Exception as e:  # noqa: BLE001
        await message.reply_text(f"Something went wrong while kanging: {e}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
