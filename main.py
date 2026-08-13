import logging
import os

from telegram import Update
from telegram.ext import Application, ApplicationBuilder, CommandHandler, ContextTypes

from bot.config import BOT_TOKEN
from bot.handlers.kang import kang_command
from bot.handlers.quote import quote_command

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Hi! I'm a kang + quote sticker bot.\n\n"
        "• Reply to a sticker/photo/gif/video with /kang to steal it into your pack.\n"
        "  If your pack was deleted, I'll just make a new one automatically.\n\n"
        "• Reply to a text message with /q to turn it into a quote sticker "
        "(with your pfp on it).\n"
        "  Use /q r to also include the message it was replying to.\n\n"
        "Send /help for more."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Commands:\n"
        "/kang (or /k) — reply to any sticker, photo, gif, or video to add it "
        "to your sticker pack. Optionally add emoji: /kang 😂\n"
        "/q — reply to a text message to turn it into a quote sticker.\n"
        "/q r — same, but includes the message being replied to, nested "
        "inside the bubble.\n\n"
        "Sticker packs are split by type (static / animated / video) since "
        "Telegram requires each pack to be one type. If you delete a pack "
        "via @Stickers, just kang again and I'll spin up a fresh one."
    )


def build_application() -> Application:
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler(["kang", "k"], kang_command))
    app.add_handler(CommandHandler("q", quote_command))

    return app


def main():
    app = build_application()

    webhook_url = os.environ.get("WEBHOOK_URL")  # set this on platforms that need webhooks
    port = int(os.environ.get("PORT", "8080"))

    if webhook_url:
        logger.info("Starting in webhook mode on port %s", port)
        app.run_webhook(
            listen="0.0.0.0",
            port=port,
            url_path=BOT_TOKEN,
            webhook_url=f"{webhook_url.rstrip('/')}/{BOT_TOKEN}",
            drop_pending_updates=True,
        )
    else:
        logger.info("Starting in polling mode")
        app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
