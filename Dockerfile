FROM python:3.11-slim

# ffmpeg is required to convert videos/gifs into Telegram's video-sticker
# (VP9 webm) format. fonts-noto-color-emoji etc. are NOT needed here since
# we ship our own font files in ./fonts.
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Render/Railway/Koyeb all inject PORT; only used if WEBHOOK_URL is set
# (otherwise the bot runs in polling mode and PORT is ignored).
ENV PORT=8080

CMD ["python", "main.py"]
