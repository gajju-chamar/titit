"""
Approximates Telegram's per-user name color assignment (the palette Telegram
Desktop/Mobile use to color a sender's name in chats) and provides an
initials-based fallback avatar for users without a profile photo.
"""

from PIL import Image, ImageDraw
from bot.utils.fontfallback import get_font, font_for_char

# Telegram's classic 7-color name palette (approx hex values).
NAME_COLORS = [
    "#E17076",  # red
    "#FAA774",  # orange
    "#A695E7",  # violet
    "#7BC862",  # green
    "#6EC9CB",  # cyan
    "#65AADD",  # blue
    "#EE7AAE",  # pink
]


def color_for_user(user_id: int) -> str:
    return NAME_COLORS[user_id % len(NAME_COLORS)]


def make_initials_avatar(name: str, user_id: int, size: int) -> Image.Image:
    """Generates a colored circle with the user's initial(s), for users
    without a profile photo (or when the fetch fails)."""
    bg = color_for_user(user_id)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((0, 0, size, size), fill=bg)

    initials = "".join(w[0] for w in name.split()[:2]) or "?"
    font_size = int(size * 0.42)

    # Pick the right backing font per character (handles vanity Unicode
    # names, e.g. stylized bold/italic letters, the same way the main
    # message renderer does) so this fallback avatar never shows tofu.
    chars_fonts = [(ch, font_for_char(ch, bold=True)) for ch in initials]
    fonts = [get_font(f, font_size) for _, f in chars_fonts]
    widths = [f.getlength(ch) for (ch, _), f in zip(chars_fonts, fonts)]
    total_w = sum(widths)
    ascent, descent = fonts[0].getmetrics() if fonts else (font_size, 0)

    x = size / 2 - total_w / 2
    y = size / 2 - (ascent + descent) / 2
    for (ch, _), f, w in zip(chars_fonts, fonts, widths):
        draw.text((x, y), ch, font=f, fill="#FFFFFF")
        x += w
    return img


def make_circular(img: Image.Image, size: int) -> Image.Image:
    img = img.convert("RGBA").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out
