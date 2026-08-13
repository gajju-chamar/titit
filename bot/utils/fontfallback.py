"""
Multi-font fallback text renderer.

Problem this solves: Telegram users often set vanity display names using
styled Unicode blocks (Mathematical Alphanumeric Symbols, e.g. "𝐁𝐨𝐥𝐝",
"𝑖𝑡𝑎𝑙𝑖𝑐", "𝕭𝖑𝖆𝖈𝖐𝖑𝖊𝖙𝖙𝖊𝖗", circled/fullwidth letters, etc). A normal UI
font (Roboto) does not contain glyphs for most of these codepoints, so
naively drawing the string produces "tofu" (☐) boxes instead of the
intended styled characters.

Fix: for every character we need to draw, walk an ordered list of
candidate fonts and pick the first one whose cmap actually contains that
codepoint. Characters are grouped into contiguous runs that share the same
font so we're not doing a draw call per character in the common case
(plain ASCII names hit the fast path immediately).
"""

import os
from functools import lru_cache
from PIL import ImageFont
from fontTools.ttLib import TTFont

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "fonts")

# Ordered by priority. Roboto variants are tried first (correct weight/style
# for normal text); the Noto fallbacks only kick in for codepoints Roboto
# doesn't cover (styled unicode letters, math symbols, misc symbols).
FONT_FILES = {
    "regular": [
        "Roboto-Regular.ttf",
        "NotoSansMath-Regular.ttf",
        "NotoSansSymbols-Regular.ttf",
        "NotoSansSymbols2-Regular.ttf",
        "NotoEmoji-Regular.ttf",
    ],
    "bold": [
        "Roboto-Bold.ttf",
        "NotoSansMath-Regular.ttf",
        "NotoSansSymbols-Regular.ttf",
        "NotoSansSymbols2-Regular.ttf",
        "NotoEmoji-Regular.ttf",
    ],
    "italic": [
        "Roboto-Italic.ttf",
        "NotoSansMath-Regular.ttf",
        "NotoSansSymbols-Regular.ttf",
        "NotoSansSymbols2-Regular.ttf",
        "NotoEmoji-Regular.ttf",
    ],
    "bold_italic": [
        "Roboto-BoldItalic.ttf",
        "NotoSansMath-Regular.ttf",
        "NotoSansSymbols-Regular.ttf",
        "NotoSansSymbols2-Regular.ttf",
        "NotoEmoji-Regular.ttf",
    ],
}


@lru_cache(maxsize=None)
def _cmap(font_file: str) -> frozenset:
    path = os.path.join(FONT_DIR, font_file)
    tt = TTFont(path, lazy=True)
    cmap = set()
    for table in tt["cmap"].tables:
        cmap.update(table.cmap.keys())
    tt.close()
    return frozenset(cmap)


@lru_cache(maxsize=None)
def _pil_font(font_file: str, size: int):
    return ImageFont.truetype(os.path.join(FONT_DIR, font_file), size=size)


def _style_key(bold: bool, italic: bool) -> str:
    if bold and italic:
        return "bold_italic"
    if bold:
        return "bold"
    if italic:
        return "italic"
    return "regular"


def font_for_char(char: str, bold: bool = False, italic: bool = False) -> str:
    """Returns the font filename that can render this character."""
    style = _style_key(bold, italic)
    codepoint = ord(char)
    for font_file in FONT_FILES[style]:
        if codepoint in (0x20, 0x09):  # space/tab render fine in any font
            return FONT_FILES[style][0]
        if codepoint in _cmap(font_file):
            return font_file
    # nothing covers it -- fall back to primary font anyway (will show
    # tofu, but that's a genuinely unsupported codepoint, e.g. private-use
    # or unassigned)
    return FONT_FILES[style][0]


def split_into_font_runs(text: str, bold: bool = False, italic: bool = False):
    """
    Splits text into consecutive runs of characters that share the same
    backing font file. Yields (substring, font_file) tuples in order.
    """
    if not text:
        return
    current_font = font_for_char(text[0], bold, italic)
    buf = [text[0]]
    for ch in text[1:]:
        f = font_for_char(ch, bold, italic)
        if f == current_font:
            buf.append(ch)
        else:
            yield "".join(buf), current_font
            buf = [ch]
            current_font = f
    yield "".join(buf), current_font


def get_font(font_file: str, size: int):
    return _pil_font(font_file, size)
