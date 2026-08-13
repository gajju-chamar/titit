"""
Composites the final quote sticker: PFP circle outside the bubble on the
bottom-left, a message bubble with rounded top-left/top-right/bottom-right
corners and a sharp sweeping tail on the bottom-left, sender name in bold
(Telegram-style per-user color) and the message text below it, with full
per-character font-fallback + entity-based bold/italic support.

Everything is rendered at SS (supersample) resolution and then downscaled
with LANCZOS for clean anti-aliased curves, then trimmed so the longer side
is exactly 512px (Telegram's static-sticker requirement).
"""

import math
from PIL import Image, ImageDraw  # noqa: F401 (Image/ImageDraw used throughout)
from bot.utils.fontfallback import get_font
from bot.utils.textlayout import layout_text
from bot.utils.avatars import color_for_user, make_circular, make_initials_avatar

SS = 3  # supersample factor for crisp curves

# Base (pre-supersample) design constants, tuned for a ~512px sticker.
PFP_SIZE = 96
BUBBLE_PAD_X = 26
BUBBLE_PAD_Y = 20
NAME_SIZE = 27
TEXT_SIZE = 30
QUOTE_TEXT_SIZE = 24
NAME_TO_TEXT_GAP = 6
LINE_GAP_EXTRA = 2
CORNER_RADIUS = 34
TAIL_WIDTH = 38
TAIL_HEIGHT = 40
MAX_BUBBLE_TEXT_WIDTH = 340
# Small horizontal gap between the pfp's right edge and the tail's tip --
# keeps the tail fully clear of the avatar circle instead of hiding behind it.
PFP_GAP = 6
CONTENT_WIDTH_SAFETY = 8  # extra px so the last glyph on a line never clips

BUBBLE_BG = (36, 47, 61, 255)          # dark theme bubble, like Telegram desktop dark
TEXT_COLOR = (255, 255, 255, 255)
QUOTE_BAR_COLOR_FALLBACK = (130, 140, 150, 255)
QUOTE_TEXT_COLOR = (170, 182, 194, 255)
QUOTE_NAME_COLOR = (255, 255, 255, 255)


def _s(v):
    return int(round(v * SS))


def _external_tangents(c1, r1, c2, r2):
    """Returns both pairs of external-tangent points between two circles,
    as ((a1, b1), (a2, b2)) where a-points lie on circle 1 and b-points on
    circle 2."""
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    d = math.hypot(dx, dy)
    theta = math.atan2(dy, dx)
    ratio = max(-1.0, min(1.0, (r1 - r2) / d))
    alpha = math.acos(ratio)
    pts = []
    for sign in (1, -1):
        a = (c1[0] + r1 * math.cos(theta + sign * alpha), c1[1] + r1 * math.sin(theta + sign * alpha))
        b = (c2[0] + r2 * math.cos(theta + sign * alpha), c2[1] + r2 * math.sin(theta + sign * alpha))
        pts.append((a, b))
    return pts


def _draw_bubble_path(size_w: int, size_h: int, radius: int, tail_w: int, tail_h: int) -> Image.Image:
    """
    Returns an RGBA image containing just the bubble shape (fill only, to be
    colored/pasted by the caller), sized (size_w + tail_w) x (size_h + tail_h),
    with a sweeping, pointed tail occupying the extra bottom-left space.

    Technique: draw a smooth connector (tangent-line bridge) between the
    bubble's own bottom-left corner circle and a small pointed tip circle
    down-and-left of it, then paint the fully-rounded bubble rect on top.
    Whatever part of the connector falls inside the bubble's outline gets
    covered, leaving a clean crescent-shaped tail with no visible seam.
    """
    W = size_w + tail_w
    H = size_h + tail_h
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    ox = tail_w  # x-offset of the bubble rect within this larger canvas
    big_c = (ox + radius, size_h - radius)
    big_r = radius
    tip_r = max(2, int(tail_w * 0.10))
    tip_c = (ox - tail_w * 0.62, size_h - radius + tail_h * 0.92)

    tangent_pairs = _external_tangents(big_c, big_r, tip_c, tip_r)
    # Pick whichever tangent pair sits further down-left (outward side) --
    # that's the one we want to bound the visible tail with.
    def score(pair):
        a, b = pair
        return a[0] + a[1] + b[0] + b[1]
    outer = min(tangent_pairs, key=score)
    (a1, b1) = outer

    fill = (255, 255, 255, 255)
    draw.ellipse((big_c[0] - big_r, big_c[1] - big_r, big_c[0] + big_r, big_c[1] + big_r), fill=fill)
    draw.ellipse((tip_c[0] - tip_r, tip_c[1] - tip_r, tip_c[0] + tip_r, tip_c[1] + tip_r), fill=fill)
    draw.polygon([a1, b1, tip_c, big_c], fill=fill)

    # Now paint the fully-rounded bubble on top; this covers the part of
    # the connector/circle that overlapped the bubble body, leaving only
    # the outward-facing sweep of the tail visible below-left.
    draw.rounded_rectangle((ox, 0, ox + size_w, size_h), radius=radius, fill=fill)

    return img


def compose_quote_sticker(
    sender_name: str,
    sender_user_id: int,
    text: str,
    entities: list,
    pfp_image: Image.Image = None,
    reply_name: str = None,
    reply_text: str = None,
) -> Image.Image:
    """
    pfp_image: PIL Image (any size/mode) of the sender's profile photo, or
               None to fall back to an initials avatar.
    reply_name/reply_text: if set (i.e. the user used "/q r"), renders a
               nested quoted-reply block above the main text, Telegram-style.
    """
    name_color = color_for_user(sender_user_id)
    name_rgb = tuple(int(name_color[i:i + 2], 16) for i in (1, 3, 5)) + (255,)

    max_w = _s(MAX_BUBBLE_TEXT_WIDTH)
    pad_x, pad_y = _s(BUBBLE_PAD_X), _s(BUBBLE_PAD_Y)

    name_font = get_font("Roboto-Bold.ttf", _s(NAME_SIZE))
    name_lines = layout_text(sender_name, [], _s(NAME_SIZE), max_w, default_bold=True)
    name_h = sum(l.height for l in name_lines) if name_lines else name_font.getmetrics()[0]

    body_lines = layout_text(text or "", entities or [], _s(TEXT_SIZE), max_w)

    quote_block_h = 0
    quote_lines = []
    quote_name_h = 0
    if reply_name is not None:
        quote_name_lines = layout_text(reply_name, [], _s(QUOTE_TEXT_SIZE), max_w, default_bold=True)
        quote_name_h = sum(l.height for l in quote_name_lines)
        quote_lines = layout_text(reply_text or "", [], _s(QUOTE_TEXT_SIZE), max_w)
        quote_body_h = sum(l.height for l in quote_lines)
        quote_block_h = quote_name_h + quote_body_h + _s(10)

    content_w = max(
        [l.width for l in name_lines] + [l.width for l in body_lines] + [l.width for l in quote_lines] + [_s(60)]
    )
    content_h = (
        name_h
        + _s(NAME_TO_TEXT_GAP)
        + (quote_block_h + _s(10) if quote_block_h else 0)
        + sum(l.height for l in body_lines)
    )

    bubble_w = int(content_w + pad_x * 2 + _s(CONTENT_WIDTH_SAFETY))
    bubble_h = int(content_h + pad_y * 2)

    radius = _s(CORNER_RADIUS)
    tail_w = _s(TAIL_WIDTH)
    tail_h = _s(TAIL_HEIGHT)
    pfp_size = _s(PFP_SIZE)
    gap = _s(PFP_GAP)
    bottom_margin = _s(4)

    # Layout, left to right: pfp | gap | tail | bubble body.
    # Tail sits entirely to the right of the pfp, so it's never hidden
    # behind the avatar circle.
    bubble_x = pfp_size + gap + tail_w
    canvas_w = bubble_x + bubble_w + _s(6)
    canvas_h = max(bubble_h + tail_h + bottom_margin, pfp_size) + _s(6)
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    # Bubble's tail-bottom (its lowest point) aligns with the pfp's bottom edge.
    bubble_y = canvas_h - bottom_margin - tail_h - bubble_h
    pfp_y = canvas_h - bottom_margin - pfp_size

    # --- Bubble (includes tail) ---
    bubble_shape = _draw_bubble_path(bubble_w, bubble_h, radius, tail_w, tail_h)
    tinted = Image.new("RGBA", bubble_shape.size, BUBBLE_BG)
    tinted.putalpha(bubble_shape.split()[3])
    canvas.alpha_composite(tinted, (bubble_x - tail_w, bubble_y))

    # --- PFP (painted last so it always reads as a full, unbroken circle) ---
    if pfp_image is not None:
        pfp_circ = make_circular(pfp_image, pfp_size)
    else:
        pfp_circ = make_circular(make_initials_avatar(sender_name, sender_user_id, pfp_size), pfp_size)
    canvas.alpha_composite(pfp_circ, (0, pfp_y))

    # --- Text content inside the bubble ---
    draw = ImageDraw.Draw(canvas)
    tx = bubble_x + pad_x
    ty = bubble_y + pad_y

    # sender name
    for line in name_lines:
        cx = tx
        for run in line.runs:
            font = get_font(run.font_file, _s(NAME_SIZE))
            draw.text((cx, ty), run.text, font=font, fill=name_rgb)
            cx += run.width
        ty += line.height
    ty += _s(NAME_TO_TEXT_GAP)

    # nested reply-quote block
    if reply_name is not None:
        bar_w = _s(4)
        block_top = ty
        block_h = quote_block_h
        draw.rounded_rectangle(
            (tx, block_top, tx + bar_w, block_top + block_h),
            radius=bar_w // 2,
            fill=name_rgb,
        )
        qx = tx + bar_w + _s(10)
        qy = block_top
        for line in quote_name_lines:
            cx = qx
            for run in line.runs:
                font = get_font(run.font_file, _s(QUOTE_TEXT_SIZE))
                draw.text((cx, qy), run.text, font=font, fill=QUOTE_NAME_COLOR)
                cx += run.width
            qy += line.height
        for line in quote_lines:
            cx = qx
            for run in line.runs:
                font = get_font(run.font_file, _s(QUOTE_TEXT_SIZE))
                draw.text((cx, qy), run.text, font=font, fill=QUOTE_TEXT_COLOR)
                cx += run.width
            qy += line.height
        ty = block_top + block_h + _s(10)

    # main message text
    for line in body_lines:
        cx = tx
        for run in line.runs:
            font = get_font(run.font_file, _s(TEXT_SIZE))
            draw.text((cx, ty), run.text, font=font, fill=TEXT_COLOR)
            cx += run.width
        ty += line.height

    # --- Downscale for anti-aliasing, then clamp so the longer side is 512 ---
    scale = 512 / max(canvas_w, canvas_h)
    final_w = max(1, round(canvas_w * scale))
    final_h = max(1, round(canvas_h * scale))
    final_img = canvas.resize((final_w, final_h), Image.LANCZOS)

    return final_img
