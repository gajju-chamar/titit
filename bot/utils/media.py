"""
Converts arbitrary incoming media (photo, gif/mp4 animation, existing sticker
of any kind) into the exact format Telegram requires for each sticker pack
type:

  static   -> PNG, max side 512px, one side must equal 512
  video    -> WEBM (VP9, no audio), max 3s, max side 512px
  animated -> TGS (lottie) -- we do NOT synthesize these from raster/video
              source (that requires vector authoring, not a media conversion
              problem). We only *re-kang* existing .tgs stickers as-is.

All conversion happens in a temp dir that's cleaned up by the caller.
"""

import os
import subprocess
from PIL import Image

MAX_SIDE = 512
MAX_VIDEO_SECONDS = 3.0


def convert_image_to_sticker_png(src_path: str, dst_path: str) -> None:
    img = Image.open(src_path)
    img = img.convert("RGBA")
    w, h = img.size
    scale = MAX_SIDE / max(w, h)
    new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
    # Telegram wants one dimension to be exactly 512
    if max(new_w, new_h) != MAX_SIDE:
        if new_w > new_h:
            new_w = MAX_SIDE
        else:
            new_h = MAX_SIDE
    img = img.resize((new_w, new_h), Image.LANCZOS)
    img.save(dst_path, "PNG")


def convert_video_to_video_sticker(src_path: str, dst_path: str) -> None:
    """
    ffmpeg must be installed on the host (see Dockerfile / nixpacks config).
    Produces a VP9 webm, no audio, capped at 3s, max side 512, even dims.
    """
    vf = (
        f"scale='if(gt(a,1),{MAX_SIDE},-2)':'if(gt(a,1),-2,{MAX_SIDE})',"
        "fps=30"
    )
    cmd = [
        "ffmpeg", "-y",
        "-i", src_path,
        "-t", str(MAX_VIDEO_SECONDS),
        "-an",
        "-vf", vf,
        "-c:v", "libvpx-vp9",
        "-b:v", "256k",
        "-crf", "30",
        "-pix_fmt", "yuva420p",
        dst_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def get_video_duration(path: str) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        path,
    ]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0
