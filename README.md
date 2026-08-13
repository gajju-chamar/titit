# Kang + Quote Sticker Bot

A fast Telegram bot for two things:

1. **`/kang`** — steal any sticker, photo, GIF, or video into your own sticker
   pack, no matter the format. If you delete a pack from `@Stickers`, the
   next `/kang` just spins up a fresh one automatically — no manual
   intervention needed.
2. **`/q`** — turn any text message into a quote sticker: a chat-bubble
   sticker with the sender's profile picture, name (in their Telegram name
   color), and message text — including their **bold**/*italic*/***bold-italic***
   formatting, and stylized Unicode names/text (like 𝐁𝐨𝐥𝐝 or 𝑖𝑡𝑎𝑙𝑖𝑐 vanity
   names) rendered correctly instead of showing tofu boxes.
   Use **`/q r`** to also nest the message it was replying to, like
   Telegram's own reply preview.

## How the kang system works

Telegram requires every sticker in a pack to be the *same format*
(static / animated / video) — you can't mix them. So this bot keeps up to
three packs per user, one per format, and tracks them in MongoDB:

- Reply with a photo, static sticker, or static image document → static PNG pack
- Reply with a video, GIF, or video sticker → video (VP9 WEBM) pack
- Reply with an animated (`.tgs`) sticker → animated pack (re-kanged as-is;
  arbitrary media can't be synthesized into Lottie/TGS, only existing `.tgs`
  stickers can be re-kanged into this pack type)

Each pack fills up to Telegram's 120-sticker limit, then automatically
rolls to a new "volume." If a pack is deleted, the bot detects that on the
next kang attempt and creates a replacement transparently.

## Setup

### 1. Get your credentials

- **Bot token**: message [@BotFather](https://t.me/BotFather) on Telegram,
  `/newbot`, and copy the token it gives you.
- **MongoDB URI**: create a free cluster at
  [MongoDB Atlas](https://www.mongodb.com/cloud/atlas/register) and copy
  the connection string (Database → Connect → Drivers).

### 2. Configure environment variables

Copy `.env.example` to `.env` and fill it in:

```bash
cp .env.example .env
```

```
BOT_TOKEN=123456:ABC-your-bot-token
MONGO_URI=mongodb+srv://user:pass@cluster.mongodb.net
MONGO_DB_NAME=kangbot
OWNER_ID=your_telegram_user_id
```

On any hosting platform, set these as environment variables in the
dashboard instead of using `.env`.

### 3. Run locally

Requires **ffmpeg** installed on your system (for video-sticker
conversion) — `apt install ffmpeg` / `brew install ffmpeg`.

```bash
pip install -r requirements.txt
python main.py
```

The bot runs in polling mode by default — no public URL or open port
needed.

## Deploying

This repo is set up to deploy on **Railway**, **Render**, **Koyeb**, and
**Replit** with minimal steps. All four just need `BOT_TOKEN` and
`MONGO_URI` set as environment variables/secrets in their dashboard —
everything else in the repo is already wired up.

### Railway

1. New Project → Deploy from GitHub repo → select this repo.
2. Railway detects `railway.json` and builds from the included
   `Dockerfile` (this is what gets you `ffmpeg`).
3. Add `BOT_TOKEN` and `MONGO_URI` under Variables.
4. Deploy. Runs in polling mode — no domain needed.

### Render

1. New → Blueprint → connect this repo. Render reads `render.yaml`
   and provisions it as a **Background Worker** (no HTTP port required,
   since the bot polls Telegram rather than receiving webhooks).
2. Fill in `BOT_TOKEN` and `MONGO_URI` when prompted (marked `sync: false`
   in the blueprint, so Render will ask for them).
3. Deploy.

### Koyeb

1. Create Service → GitHub → select this repo. Koyeb auto-detects the
   `Dockerfile`.
2. Set service type to **Worker** (not Web) since the bot doesn't need to
   receive HTTP traffic.
3. Add `BOT_TOKEN` and `MONGO_URI` as secrets/env vars.
4. Deploy. (`koyeb.yaml` in the repo documents this same config if you
   prefer the Koyeb CLI: `koyeb deploy`.)

### Replit

1. Import this repo into a new Repl.
2. Replit reads `replit.nix` (installs Python + ffmpeg) and `.replit`
   (install deps, then run `main.py`).
3. Open the Secrets tab (🔒) and add `BOT_TOKEN` and `MONGO_URI`.
4. Click Run. For always-on hosting, use Replit's **Deployments** feature
   (Reserved VM or Autoscale) rather than relying on the dev Repl staying
   open.

### Webhook mode (optional)

All of the above run in **polling** mode by default, which is the
simplest and needs no public URL. If you'd rather use webhooks (e.g. to
avoid keeping a worker process alive), set a `WEBHOOK_URL` environment
variable to your service's public HTTPS URL — `main.py` will
automatically switch to `run_webhook` and bind to `$PORT`.

## Project structure

```
bot/
  config.py              env var loading
  database.py             Mongo layer (active pack tracking per user/type)
  handlers/
    kang.py                /kang and /k
    quote.py                /q and /q r
  utils/
    media.py                image/video -> sticker format conversion (ffmpeg)
    packnames.py             pack name/title generation + volume rolling
    fontfallback.py          per-character font selection (handles styled Unicode)
    entities.py               Telegram UTF-16 entity offset -> Python index mapping
    textlayout.py             word-wrap + multi-font run layout
    avatars.py                Telegram name-color palette + initials fallback avatar
    quote_render.py           the actual bubble/tail/pfp/text compositor
fonts/                    Roboto (Regular/Bold/Italic/BoldItalic) + Noto fallback fonts
main.py                   entrypoint, command registration, polling/webhook switch
Dockerfile                used by Railway/Render/Koyeb (includes ffmpeg)
railway.json / render.yaml / koyeb.yaml / .replit / replit.nix / Procfile
```

## Notes & limitations

- Animated (`.tgs`/Lottie) stickers can only be *re-kanged as-is* — the bot
  can't synthesize a Lottie animation from a photo or video, since that's
  vector authoring, not media conversion. GIFs and videos go into the
  **video** sticker pack (VP9 WEBM) instead, which Telegram fully supports.
- Compound/ZWJ emoji sequences (e.g. 👨‍👩‍👧‍👦) passed as custom `/kang` emoji
  tags are split per-codepoint rather than kept as one unit — fine for
  everyday single emoji, less so for family/skin-tone-modified emoji.
- The quote sticker only renders **text** messages/captions (with their
  formatting) — it doesn't render photos, stickers, or other media as the
  "quoted" content.
